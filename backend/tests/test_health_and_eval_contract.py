"""Smoke tests for health endpoint and eval API flag gating."""

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app


def test_health_endpoint() -> None:
    """Verify /health returns 200 ok."""
    app = create_app()
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_eval_routes_disabled_by_default(monkeypatch) -> None:
    """Verify eval routes are not mounted when ENABLE_EVAL_API is false."""
    monkeypatch.setenv("ENABLE_EVAL_API", "false")
    get_settings.cache_clear()
    app = create_app()
    client = TestClient(app)
    resp = client.post(
        "/api/eval/conversations",
        json={"awb": "AWB123", "tms_api_key": "key123"},
    )
    assert resp.status_code == 404
    get_settings.cache_clear()


def test_eval_routes_mounted_when_enabled(monkeypatch) -> None:
    """Verify eval routes exist and validate request schema when ENABLE_EVAL_API is true."""
    monkeypatch.setenv("ENABLE_EVAL_API", "true")
    get_settings.cache_clear()
    app = create_app()
    client = TestClient(app)
    resp = client.post(
        "/api/eval/conversations",
        json={"awb": "AWB123", "tms_api_key": "key123"},
    )
    assert resp.status_code == 501
    get_settings.cache_clear()
