"""Nyaya Saathi as an MCP server.

Add it to Claude Desktop or Claude Code, then ask Claude things like
"Explain the notice at ~/Downloads/notice.pdf in Hindi" or
"Draft a reply to this rent agreement asking for a shorter lock-in".

Claude Code:     claude mcp add nyaya-saathi -- python /path/to/nyaya-saathi/mcp_server.py
Claude Desktop:  see README.md for the JSON config.
"""

from __future__ import annotations

import mimetypes
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from nyaya import decoder
from nyaya.decoder import DecoderError, Document
from nyaya.prompts import LANGUAGES
from nyaya.samples import SAMPLES, sample_document

server = MCPServer(
    name="nyaya-saathi",
    instructions=(
        "Tools to explain Indian legal and financial documents (rent agreements, legal notices, "
        "bank letters) in plain language, flag risky clauses and draft replies. "
        "Give either a local file path (PDF, image or .txt) or the document text. "
        f"Language codes: {', '.join(LANGUAGES)}."
    ),
)


def _load(path: str = "", text: str = "") -> Document:
    if path:
        p = Path(path).expanduser()
        if not p.is_file():
            raise DecoderError(f"File not found: {p}")
        media_type = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        return Document(media_type, p.read_bytes(), p.name)
    if text.strip():
        return Document.from_text(text)
    raise DecoderError("Give either a file path or the document text.")


@server.tool()
def decode_legal_document(path: str = "", text: str = "", language: str = "en") -> str:
    """Explain a legal or financial document in plain language.

    Returns a summary, deadlines, amounts, risky clauses with exact quotes
    (each checked against the document text when available), options and
    next steps.

    Args:
        path: Local path to a PDF, image (JPG/PNG/WEBP) or .txt file.
        text: The document text, if there is no file.
        language: en, hi, hinglish, bn, ta, te or mr.
    """
    doc = _load(path, text)
    analysis = decoder.analyze(doc, language)
    checks = decoder.verify_quotes(analysis, doc)
    md = decoder.analysis_to_markdown(analysis)
    if any(c is False for c in checks):
        bad = [f.title for f, c in zip(analysis.risk_flags, checks) if c is False]
        md += "\n\n**Quote check:** could not find the exact words for: " + "; ".join(bad) + ". Check the original."
    elif checks and all(checks):
        md += "\n\n**Quote check:** every quoted clause was found word for word in the document."
    return md


@server.tool()
def draft_reply_letter(path: str = "", text: str = "", my_side: str = "", language: str = "en") -> str:
    """Draft a polite, firm reply to a legal notice or a letter asking for changes to an agreement.

    Args:
        path: Local path to the document (PDF, image or .txt).
        text: The document text, if there is no file.
        my_side: The reader's side of the story and what they want.
        language: en, hi, hinglish, bn, ta, te or mr.
    """
    doc = _load(path, text)
    analysis = decoder.analyze(doc, language)
    reply = decoder.draft_reply(doc, analysis, my_side, language)
    notes = "\n".join(f"- {n}" for n in reply.notes_for_you)
    return f"**Subject:** {reply.subject}\n\n{reply.body}\n\n**Before you send:**\n{notes}"


@server.resource("nyaya://samples/{sample_id}")
def sample(sample_id: str) -> str:
    """A fictional sample document: rent_agreement, cheque_bounce_notice or loan_recovery_notice."""
    return sample_document(sample_id).text or ""


@server.prompt()
def explain_my_notice(path: str, language: str = "en") -> str:
    """Explain a notice and suggest what to do."""
    return (
        f"Use decode_legal_document on {path} with language {language}. Then tell me in three sentences "
        "the most important thing I must do and by when."
    )


if __name__ == "__main__":
    server.run()
