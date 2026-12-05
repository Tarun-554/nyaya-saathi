"""Nyaya Saathi web app.

Run:  uvicorn app:app --reload   then open http://localhost:8000
"""

from __future__ import annotations

import os
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Dict, List, Optional

import anthropic
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from nyaya import decoder
from nyaya.decoder import DecoderError, Document
from nyaya.prompts import LANGUAGES
from nyaya.samples import SAMPLES, demo_reply, example_analysis, sample_document
from nyaya.schema import DocumentAnalysis

STATIC = Path(__file__).resolve().parent / "static"
MAX_SESSIONS = 100


def demo_mode() -> bool:
    return os.environ.get("NYAYA_DEMO_MODE", "0") == "1"


class Session(BaseModel):
    doc_media_type: str
    doc_name: str
    doc_data: bytes
    analysis: DocumentAnalysis
    lang: str
    sample_id: Optional[str] = None

    @property
    def doc(self) -> Document:
        return Document(self.doc_media_type, self.doc_data, self.doc_name)


# Documents stay in memory only, never on disk, and the oldest are dropped.
SESSIONS: "OrderedDict[str, Session]" = OrderedDict()

app = FastAPI(title="Nyaya Saathi")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _remember(session: Session) -> str:
    sid = uuid.uuid4().hex
    SESSIONS[sid] = session
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.popitem(last=False)
    return sid


def _session(sid: str) -> Session:
    session = SESSIONS.get(sid)
    if session is None:
        raise HTTPException(404, "This document is no longer in memory. Please analyse it again.")
    return session


def _api_error(exc: Exception) -> HTTPException:
    if isinstance(exc, DecoderError):
        return HTTPException(400, str(exc))
    if isinstance(exc, anthropic.AuthenticationError):
        return HTTPException(503, "No valid Claude API credentials. Run `ant auth login` or set ANTHROPIC_API_KEY, or start with NYAYA_DEMO_MODE=1.")
    if isinstance(exc, anthropic.RateLimitError):
        return HTTPException(429, "Too many requests right now. Please wait a minute and try again.")
    if isinstance(exc, anthropic.APIConnectionError):
        return HTTPException(502, "Could not reach the Claude API. Check your internet connection.")
    if isinstance(exc, anthropic.APIStatusError):
        return HTTPException(502, f"The Claude API returned an error: {exc.message}")
    if isinstance(exc, TypeError) and "auth" in str(exc).lower():
        return HTTPException(503, "No Claude API credentials found. Run `ant auth login` or set ANTHROPIC_API_KEY, or start with NYAYA_DEMO_MODE=1.")
    raise exc


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config() -> Dict:
    return {
        "demo_mode": demo_mode(),
        "model": decoder.MODEL,
        "languages": [{"code": k, "name": v.split(" (")[0]} for k, v in LANGUAGES.items()],
        "samples": [{"id": k, "title": v} for k, v in SAMPLES.items()],
    }


@app.get("/api/samples/{sample_id}")
def get_sample(sample_id: str) -> Dict:
    try:
        doc = sample_document(sample_id)
    except KeyError:
        raise HTTPException(404, "Unknown sample")
    return {"id": sample_id, "title": SAMPLES[sample_id], "text": doc.text}


@app.post("/api/analyze")
async def analyze(
    lang: str = Form("en"),
    text: str = Form(""),
    sample_id: str = Form(""),
    file: Optional[UploadFile] = File(None),
) -> Dict:
    if lang not in LANGUAGES:
        lang = "en"
    if sample_id:
        try:
            doc = sample_document(sample_id)
        except KeyError:
            raise HTTPException(404, "Unknown sample")
    elif file is not None and file.filename:
        data = await file.read()
        media_type = (file.content_type or "").split(";")[0]
        if media_type in ("", "application/octet-stream"):
            name = file.filename.lower()
            media_type = (
                "application/pdf" if name.endswith(".pdf")
                else "image/jpeg" if name.endswith((".jpg", ".jpeg"))
                else "image/png" if name.endswith(".png")
                else "text/plain" if name.endswith(".txt")
                else media_type
            )
        doc = Document(media_type, data, file.filename)
    elif text.strip():
        doc = Document.from_text(text)
    else:
        raise HTTPException(400, "Upload a file, paste some text, or pick a sample.")

    try:
        doc.validate()
    except DecoderError as exc:
        raise HTTPException(400, str(exc))

    if demo_mode():
        analysis = example_analysis(sample_id, lang) if sample_id else None
        if analysis is None:
            raise HTTPException(400, "Demo mode only works with the built-in samples. Add an API key to analyse your own documents.")
    else:
        try:
            analysis = decoder.analyze(doc, lang)
        except Exception as exc:  # noqa: BLE001 - mapped to a friendly HTTP error
            raise _api_error(exc)

    sid = _remember(Session(
        doc_media_type=doc.media_type, doc_name=doc.name, doc_data=doc.data,
        analysis=analysis, lang=lang, sample_id=sample_id or None,
    ))
    return {
        "session_id": sid,
        "analysis": analysis.model_dump(),
        "quote_checks": decoder.verify_quotes(analysis, doc),
        "demo": demo_mode(),
    }


class AskBody(BaseModel):
    session_id: str
    question: str
    history: List[Dict[str, str]] = []


@app.post("/api/ask")
def ask(body: AskBody) -> Dict:
    session = _session(body.session_id)
    if demo_mode():
        return {"answer": "Follow-up questions need a Claude API key. In demo mode you can explore the sample results above."}
    try:
        answer = decoder.ask(session.doc, session.analysis, body.question, body.history[-10:], session.lang)
    except Exception as exc:  # noqa: BLE001
        raise _api_error(exc)
    return {"answer": answer}


class ReplyBody(BaseModel):
    session_id: str
    my_side: str = ""


@app.post("/api/reply")
def reply(body: ReplyBody) -> Dict:
    session = _session(body.session_id)
    if demo_mode():
        return demo_reply(session.analysis).model_dump()
    try:
        draft = decoder.draft_reply(session.doc, session.analysis, body.my_side, session.lang)
    except Exception as exc:  # noqa: BLE001
        raise _api_error(exc)
    return draft.model_dump()
