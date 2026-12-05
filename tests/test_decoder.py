from types import SimpleNamespace

import pytest

from nyaya import decoder
from nyaya.decoder import DecoderError, Document
from nyaya.samples import SAMPLES, example_analysis, sample_document
from nyaya.schema import DocumentAnalysis


class FakeStream:
    def __init__(self, message):
        self.message = message

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self.message


class FakeClient:
    """Records the request and returns a canned message, so tests need no API key."""

    def __init__(self, message):
        self.calls = []
        outer = self

        class Messages:
            def stream(self, **kwargs):
                outer.calls.append(kwargs)
                return FakeStream(message)

        self.beta = SimpleNamespace(messages=Messages())


def message(parsed=None, text="", stop_reason="end_turn"):
    content = [SimpleNamespace(type="text", text=text)] if text else []
    return SimpleNamespace(parsed_output=parsed, content=content, stop_reason=stop_reason, stop_details=None)


@pytest.mark.parametrize("sample_id", list(SAMPLES))
def test_example_quotes_are_in_the_document(sample_id):
    analysis = example_analysis(sample_id)
    checks = decoder.verify_quotes(analysis, sample_document(sample_id))
    assert checks and all(checks)


def test_invented_quote_is_caught():
    analysis = example_analysis("rent_agreement")
    analysis.risk_flags[0].quote = "The tenant must give the landlord a kidney."
    checks = decoder.verify_quotes(analysis, sample_document("rent_agreement"))
    assert checks[0] is False


def test_quote_with_ellipsis_and_curly_quotes():
    doc = Document.from_text("The Lessor may terminate this agreement at any time by giving 7 days' notice.")
    analysis = example_analysis("rent_agreement")
    analysis.risk_flags = analysis.risk_flags[:1]
    analysis.risk_flags[0].quote = "The Lessor may terminate ... by giving 7 days’ notice"
    assert decoder.verify_quotes(analysis, doc) == [True]


def test_pdf_quotes_are_not_checked():
    analysis = example_analysis("rent_agreement")
    doc = Document("application/pdf", b"%PDF-1.4 fake", "x.pdf")
    assert set(decoder.verify_quotes(analysis, doc)) == {None}


def test_analyze_sends_document_and_uses_structured_output():
    expected = example_analysis("cheque_bounce_notice")
    client = FakeClient(message(parsed=expected))
    result = decoder.analyze(sample_document("cheque_bounce_notice"), "hi", client=client)
    assert result == expected
    call = client.calls[0]
    assert call["model"] == decoder.MODEL
    assert call["output_format"] is DocumentAnalysis
    assert call["fallbacks"] == "default"
    assert decoder.FALLBACK_BETA in call["betas"]
    doc_block, text_block = call["messages"][0]["content"]
    assert doc_block["type"] == "document" and doc_block["source"]["type"] == "text"
    assert doc_block["cache_control"] == {"type": "ephemeral"}
    assert "Hindi" in text_block["text"]


def test_pdf_and_image_blocks():
    pdf = Document("application/pdf", b"%PDF-1.4", "n.pdf").to_block()
    assert pdf["source"]["media_type"] == "application/pdf" and pdf["source"]["type"] == "base64"
    img = Document("image/jpeg", b"\xff\xd8\xff", "n.jpg").to_block()
    assert img["type"] == "image" and img["source"]["media_type"] == "image/jpeg"


def test_refusal_becomes_friendly_error():
    client = FakeClient(message(stop_reason="refusal"))
    with pytest.raises(DecoderError):
        decoder.analyze(Document.from_text("hello"), client=client)


def test_unsupported_and_empty_files_are_rejected():
    with pytest.raises(DecoderError):
        Document("application/zip", b"PK", "a.zip").validate()
    with pytest.raises(DecoderError):
        Document.from_text("").validate()


def test_ask_includes_history_and_returns_text():
    client = FakeClient(message(text="Yes, within 15 days."))
    answer = decoder.ask(
        sample_document("cheque_bounce_notice"),
        example_analysis("cheque_bounce_notice"),
        "When must I pay?",
        history=[{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}],
        client=client,
    )
    assert answer == "Yes, within 15 days."
    roles = [m["role"] for m in client.calls[0]["messages"]]
    assert roles == ["user", "assistant", "user", "assistant", "user"]


def test_markdown_has_disclaimer_and_quotes():
    md = decoder.analysis_to_markdown(example_analysis("rent_agreement"))
    assert "15100" in md and "> The Lessor may terminate" in md
