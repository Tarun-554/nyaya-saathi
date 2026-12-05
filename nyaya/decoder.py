"""Talks to the Claude API: explain a document, answer questions, draft a reply."""

from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import dataclass
from typing import Iterable, List, Optional

import anthropic

from .prompts import ANALYSIS_SYSTEM, QA_SYSTEM, REPLY_SYSTEM, language_instruction
from .schema import DocumentAnalysis, ReplyDraft

MODEL = os.environ.get("NYAYA_MODEL", "claude-opus-5-5")
# If a safety classifier declines a request, the API retries it on a
# suitable fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

PDF_TYPES = {"application/pdf"}
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
TEXT_TYPES = {"text/plain", "text/markdown"}

MAX_BYTES = 30 * 1024 * 1024  # the API accepts requests up to 32 MB


class DecoderError(Exception):
    """A problem worth showing to the user as-is."""


@dataclass
class Document:
    """A document the user gave us: a PDF, a photo, or pasted text."""

    media_type: str
    data: bytes
    name: str = "document"

    @classmethod
    def from_text(cls, text: str, name: str = "pasted text") -> "Document":
        return cls("text/plain", text.encode("utf-8"), name)

    @property
    def text(self) -> Optional[str]:
        if self.media_type in TEXT_TYPES:
            return self.data.decode("utf-8", errors="replace")
        return None

    def validate(self) -> None:
        if not self.data:
            raise DecoderError("The document is empty.")
        if len(self.data) > MAX_BYTES:
            raise DecoderError("The file is larger than 30 MB. Try a smaller scan or fewer pages.")
        if self.media_type not in PDF_TYPES | IMAGE_TYPES | TEXT_TYPES:
            raise DecoderError(
                f"Unsupported file type {self.media_type!r}. Upload a PDF, a photo (JPG, PNG, WEBP) or paste the text."
            )

    def to_block(self) -> dict:
        """The Claude API content block for this document.

        The block is marked for prompt caching, so a chat of follow-up
        questions reuses it instead of paying for the whole document each turn.
        """
        cache = {"type": "ephemeral"}
        if self.media_type in PDF_TYPES:
            return {
                "type": "document",
                "title": self.name,
                "source": {
                    "type": "base64",
                    "media_type": "application/pdf",
                    "data": base64.standard_b64encode(self.data).decode("ascii"),
                },
                "cache_control": cache,
            }
        if self.media_type in IMAGE_TYPES:
            return {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": self.media_type,
                    "data": base64.standard_b64encode(self.data).decode("ascii"),
                },
                "cache_control": cache,
            }
        return {
            "type": "document",
            "title": self.name,
            "source": {"type": "text", "media_type": "text/plain", "data": self.text or ""},
            "cache_control": cache,
        }


def _client() -> anthropic.Anthropic:
    # Credentials come from ANTHROPIC_API_KEY or an `ant auth login` profile.
    return anthropic.Anthropic()


def _check_stop(message) -> None:
    if message.stop_reason == "refusal":
        reason = getattr(message.stop_details, "explanation", None) if message.stop_details else None
        raise DecoderError("Claude could not help with this document." + (f" {reason}" if reason else ""))
    if message.stop_reason == "max_tokens":
        raise DecoderError("The answer was too long and got cut off. Try a shorter document or fewer pages.")


def _structured(system: str, content: List[dict], output_format, effort: str = "high", client=None):
    client = client or _client()
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=32000,
        system=system,
        thinking={"type": "adaptive"},
        output_config={"effort": effort},
        output_format=output_format,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        messages=[{"role": "user", "content": content}],
    ) as stream:
        message = stream.get_final_message()
    _check_stop(message)
    parsed = message.parsed_output
    if parsed is None:
        raise DecoderError("Claude's answer could not be read. Please try again.")
    return parsed


def analyze(doc: Document, lang: str = "en", client=None) -> DocumentAnalysis:
    """Explain a document and flag risky clauses."""
    doc.validate()
    content = [
        doc.to_block(),
        {
            "type": "text",
            "text": "Explain this document for me and flag anything risky. " + language_instruction(lang),
        },
    ]
    analysis: DocumentAnalysis = _structured(ANALYSIS_SYSTEM, content, DocumentAnalysis, "high", client)
    return analysis


def draft_reply(
    doc: Document,
    analysis: DocumentAnalysis,
    my_side: str = "",
    lang: str = "en",
    client=None,
) -> ReplyDraft:
    """Draft a reply letter to the sender of the document."""
    doc.validate()
    notes = my_side.strip() or "(The reader gave no notes. Use placeholders for their side of the story.)"
    content = [
        doc.to_block(),
        {
            "type": "text",
            "text": (
                "Here is the explanation you already gave me:\n"
                f"{analysis.model_dump_json(indent=1)}\n\n"
                f"My side of the story and what I want:\n{notes}\n\n"
                "Draft a reply letter to the sender. " + language_instruction(lang)
            ),
        },
    ]
    return _structured(REPLY_SYSTEM, content, ReplyDraft, "medium", client)


def ask(
    doc: Document,
    analysis: DocumentAnalysis,
    question: str,
    history: Iterable[dict] = (),
    lang: str = "en",
    client=None,
) -> str:
    """Answer a follow-up question about the document."""
    doc.validate()
    if not question.strip():
        raise DecoderError("Please type a question.")
    client = client or _client()
    messages: List[dict] = [
        {
            "role": "user",
            "content": [
                doc.to_block(),
                {
                    "type": "text",
                    "text": "Your explanation of this document:\n" + analysis.model_dump_json(indent=1),
                },
            ],
        },
        {"role": "assistant", "content": "I've read the document and my explanation. What would you like to know?"},
    ]
    for turn in history:
        if turn.get("role") in ("user", "assistant") and turn.get("content"):
            messages.append({"role": turn["role"], "content": str(turn["content"])})
    messages.append({"role": "user", "content": question.strip() + "\n\n" + language_instruction(lang)})

    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=16000,
        system=QA_SYSTEM,
        thinking={"type": "adaptive"},
        output_config={"effort": "medium"},
        betas=[FALLBACK_BETA],
        fallbacks="default",
        messages=messages,
    ) as stream:
        message = stream.get_final_message()
    _check_stop(message)
    return "".join(b.text for b in message.content if b.type == "text").strip()


# ---------------------------------------------------------------------------
# Grounding check: every quote must really be in the document.
# ---------------------------------------------------------------------------

def _normalise(s: str) -> str:
    s = s.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def verify_quotes(analysis: DocumentAnalysis, doc: Document) -> List[Optional[bool]]:
    """For each risk flag, True if its quote appears in the document text.

    Returns None for each flag when the document is a PDF or photo, because
    we do not have its text locally to check against.
    """
    text = doc.text
    if text is None:
        return [None for _ in analysis.risk_flags]
    haystack = _normalise(text)
    results = []
    for flag in analysis.risk_flags:
        quote = _normalise(flag.quote.strip(" .\"'…"))
        # Allow quotes that use "..." to skip words: every piece must be present.
        pieces = [p.strip() for p in re.split(r"\.\.\.|…", quote) if p.strip()]
        results.append(bool(pieces) and all(p in haystack for p in pieces))
    return results


def analysis_to_markdown(analysis: DocumentAnalysis) -> str:
    """Render an analysis as Markdown, for the CLI and the MCP server."""
    a = analysis
    out = [f"# {a.document_type}", "", f"**{a.one_line}**", "", a.plain_summary, ""]
    label = {"act_today": "Act today", "act_this_week": "Act this week", "no_rush": "No rush"}[a.urgency]
    out += [f"**Urgency: {label}.** {a.urgency_reason}", ""]
    if a.key_dates:
        out.append("## Key dates")
        out += [f"- {'⏰ ' if d.is_deadline else ''}**{d.date}**: {d.what_happens}" for d in a.key_dates]
        out.append("")
    if a.money:
        out.append("## Money")
        out += [f"- **{m.amount}**: {m.what_for}" for m in a.money]
        out.append("")
    if a.what_they_want:
        out.append("## What they want from you")
        out += [f"- {w}" for w in a.what_they_want]
        out.append("")
    if a.risk_flags:
        out.append("## Risky clauses")
        for f in a.risk_flags:
            out += [
                f"### [{f.severity.upper()}] {f.title}",
                f"> {f.quote}",
                "",
                f"{f.explanation} **Why it matters:** {f.why_it_matters} **What to do:** {f.what_to_do}",
                "",
            ]
    if a.laws_mentioned:
        out.append("## Laws mentioned")
        out += [f"- **{l.name}**: {l.plain_meaning}" for l in a.laws_mentioned]
        out.append("")
    if a.your_options:
        out.append("## Your options")
        out += [f"- {o}" for o in a.your_options]
        out.append("")
    if a.next_steps:
        out.append("## Next steps")
        out += [f"{i}. {s.step} ({s.by_when})" for i, s in enumerate(a.next_steps, 1)]
        out.append("")
    if a.questions_for_a_lawyer:
        out.append("## Questions to ask a lawyer")
        out += [f"- {q}" for q in a.questions_for_a_lawyer]
        out.append("")
    if a.missing_or_unclear:
        out.append("## Missing or unclear")
        out += [f"- {m}" for m in a.missing_or_unclear]
        out.append("")
    out.append(
        "_Nyaya Saathi is not a lawyer and this is not legal advice. Free legal aid: NALSA helpline 15100._"
    )
    return "\n".join(out)


def analysis_from_json(data: str | dict) -> DocumentAnalysis:
    if isinstance(data, str):
        data = json.loads(data)
    return DocumentAnalysis.model_validate(data)
