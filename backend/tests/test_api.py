"""API tests with no Gemini key: proves the app degrades gracefully instead of breaking."""
import pytest
from fastapi.testclient import TestClient

import main
from gemini_service import GeminiService


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "gemini", GeminiService(client=None))  # no key -> offline mode
    main.gemini.client = None
    main._hits.clear()
    with TestClient(main.app) as c:
        yield c


def test_health_reports_offline_mode(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["mode"] == "offline-rules"


def test_guardian_code_format(client):
    code = client.post("/api/guardian/new").json()["code"]
    assert len(code) == 6 and code.isalnum()


def test_analyze_text_offline_flags_scam(client):
    r = client.post("/api/analyze-text", json={"text": "CBI officer: you are under digital arrest, transfer money to safe account"})
    assert r.status_code == 200
    a = r.json()["analysis"]
    assert r.json()["source"] == "offline-rules" and a["risk_level"] == "danger"


def test_gemini_only_routes_return_clear_503(client):
    assert client.post("/api/complaint", json={"transcript": ["x"]}).status_code == 503
    assert client.post("/api/tts", json={"text": "hi"}).status_code == 503


def test_image_rejects_wrong_type(client):
    main.gemini.client = object()  # pretend configured so we reach the type check
    r = client.post("/api/analyze-image", files={"file": ("a.txt", b"hello", "text/plain")})
    assert r.status_code == 415


def test_rate_limit(client):
    codes = [client.post("/api/guardian/new").status_code for _ in range(22)]
    assert codes.count(429) >= 1


def test_end_to_end_guardian_gets_alert_from_session(client):
    """User session sees a scam -> the guardian's phone socket receives the alert."""
    code = "ZZ2345"
    with client.websocket_connect(f"/ws/guardian/{code}") as guardian:
        with client.websocket_connect("/ws/session") as user:
            user.send_json({"type": "start", "language": "en", "guardian_code": code, "user_name": "Asha"})
            assert user.receive_json()["type"] == "ready"
            user.send_json({"type": "transcript", "final": True, "text": "This is CBI, you are under digital arrest, transfer to the safe account, do not tell anyone"})
            msg = guardian.receive_json()
            while msg["type"] != "alert":
                msg = guardian.receive_json()
            assert msg["user_name"] == "Asha"
