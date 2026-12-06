from fastapi.testclient import TestClient
from app.config import settings
from app.main import app


def test_validation_and_auth(monkeypatch):
    for k in ["API_KEY", "DATABASE_URL", "READONLY_DATABASE_URL"]:
        monkeypatch.setenv(k, "test")
    settings.cache_clear()
    with TestClient(app) as c:
        assert c.get("/health").status_code == 401
        assert c.get("/health", headers={"X-API-Key": "test"}).json() == {"status": "ok"}
        for q in [" ", "a" * 2001]:
            assert c.post("/chat", json={"question": q}, headers={"X-API-Key": "test"}).status_code == 422
    settings.cache_clear()
