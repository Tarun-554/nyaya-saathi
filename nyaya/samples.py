"""Sample documents and pre-written example results for demo mode.

Demo mode (NYAYA_DEMO_MODE=1) lets anyone click through the app without an
API key. The example results in samples/analyses/ were written by hand to
show the format. With an API key, every analysis is done live by Claude.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from .decoder import Document, analysis_from_json
from .schema import DocumentAnalysis, ReplyDraft

ROOT = Path(__file__).resolve().parent.parent / "samples"

SAMPLES: Dict[str, str] = {
    "rent_agreement": "Rent agreement with one-sided clauses (Bengaluru)",
    "cheque_bounce_notice": "Cheque bounce legal notice, Section 138 (Indore)",
    "loan_recovery_notice": "Education loan recovery letter (Pune)",
}


def sample_document(sample_id: str) -> Document:
    if sample_id not in SAMPLES:
        raise KeyError(sample_id)
    text = (ROOT / f"{sample_id}.txt").read_text(encoding="utf-8")
    return Document.from_text(text, name=SAMPLES[sample_id])


def example_analysis(sample_id: str, lang: str = "en") -> Optional[DocumentAnalysis]:
    for candidate in (ROOT / "analyses" / f"{sample_id}.{lang}.json", ROOT / "analyses" / f"{sample_id}.en.json"):
        if candidate.exists():
            return analysis_from_json(candidate.read_text(encoding="utf-8"))
    return None


def demo_reply(analysis: DocumentAnalysis) -> ReplyDraft:
    wants = "\n".join(f"- {f.title}: {f.what_to_do}" for f in analysis.risk_flags[:5])
    return ReplyDraft(
        subject=f"Re: {analysis.document_type}",
        body=(
            "Dear Sir/Madam,\n\n"
            f"I refer to your {analysis.document_type.lower()} dated [date]. "
            "I have read it carefully and would like to raise the following points:\n\n"
            f"{wants}\n\n"
            "I request you to share copies of all documents you rely on and to confirm the above in writing.\n\n"
            "Yours faithfully,\n[Your name]\n[Date]"
        ),
        notes_for_you=[
            "This is demo mode: the letter is built from a template. Add an API key for a reply Claude writes for your case.",
            "Send by registered post or email and keep proof of sending.",
        ],
    )
