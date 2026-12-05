import pytest
from fastapi.testclient import TestClient

import app as webapp


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("NYAYA_DEMO_MODE", "1")
    return TestClient(webapp.app)


def test_index_and_config(client):
    assert "Nyaya Saathi" in client.get("/").text
    cfg = client.get("/api/config").json()
    assert cfg["demo_mode"] is True
    assert {s["id"] for s in cfg["samples"]} == {"rent_agreement", "cheque_bounce_notice", "loan_recovery_notice"}


def test_demo_analyze_ask_and_reply(client):
    r = client.post("/api/analyze", data={"sample_id": "rent_agreement", "lang": "en"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["analysis"]["risk_flags"] and all(body["quote_checks"])
    sid = body["session_id"]
    assert client.post("/api/ask", json={"session_id": sid, "question": "?"}).status_code == 200
    reply = client.post("/api/reply", json={"session_id": sid, "my_side": "shorter lock-in"}).json()
    assert "Dear" in reply["body"]


def test_demo_mode_refuses_own_documents(client):
    r = client.post("/api/analyze", data={"text": "some notice"})
    assert r.status_code == 400


def test_missing_input(client):
    assert client.post("/api/analyze", data={}).status_code == 400


def test_unknown_session(client):
    assert client.post("/api/ask", json={"session_id": "nope", "question": "?"}).status_code == 404


def test_live_mode_uses_decoder(monkeypatch):
    monkeypatch.setenv("NYAYA_DEMO_MODE", "0")
    from nyaya.samples import example_analysis

    calls = {}

    def fake_analyze(doc, lang):
        calls["lang"] = lang
        return example_analysis("loan_recovery_notice")

    monkeypatch.setattr(webapp.decoder, "analyze", fake_analyze)
    r = TestClient(webapp.app).post("/api/analyze", data={"text": "loan letter", "lang": "ta"})
    assert r.status_code == 200 and calls["lang"] == "ta"
    # Quotes from another document are flagged as not found.
    assert r.json()["quote_checks"] and not any(r.json()["quote_checks"])
