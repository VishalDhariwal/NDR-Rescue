"""Tests for DATABASE_URL normalization and single-URL SPA static serving."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app


def test_database_url_normalization_for_supabase_and_render() -> None:
    s1 = Settings(database_url="postgres://user:pass@db.supabase.co:5432/postgres?sslmode=require")
    assert s1.database_url == "postgresql+psycopg://user:pass@db.supabase.co:5432/postgres?sslmode=require"

    s2 = Settings(database_url="postgresql://user:pass@host:5432/db")
    assert s2.database_url == "postgresql+psycopg://user:pass@host:5432/db"

    s3 = Settings(database_url="postgresql+psycopg://user:pass@host:5432/db")
    assert s3.database_url == "postgresql+psycopg://user:pass@host:5432/db"

    s4 = Settings(database_url="sqlite:///./test.db")
    assert s4.database_url == "sqlite:///./test.db"


def test_spa_serving_and_api_404_isolation(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "index.html").write_text("<html><body>NDR SPA</body></html>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")

    monkeypatch.setenv("STATIC_DIR", str(tmp_path))
    get_settings.cache_clear()
    app = create_app()
    client = TestClient(app)

    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert "NDR SPA" in root_resp.text

    ui_route = client.get("/shipments/AWB123")
    assert ui_route.status_code == 200
    assert "NDR SPA" in ui_route.text

    asset_resp = client.get("/assets/app.js")
    assert asset_resp.status_code == 200
    assert "console.log('ok')" in asset_resp.text

    api_miss = client.get("/api/does-not-exist")
    assert api_miss.status_code == 404

    traversal = client.get("/../../etc/passwd")
    assert traversal.status_code == 200
    assert "NDR SPA" in traversal.text
    get_settings.cache_clear()
