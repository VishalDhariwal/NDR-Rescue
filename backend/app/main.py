"""FastAPI application entry point (serves API + built React SPA)."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.eval import router as eval_router
from app.api.health import router as health_router
from app.api.ops import router as ops_router
from app.config import get_settings


def _resolve_static_dir(configured: str | None) -> Path | None:
    """Locate built frontend directory for single-URL serving."""
    candidates: list[Path] = []
    if configured:
        candidates.append(Path(configured))
    repo_backend = Path(__file__).resolve().parents[2]
    candidates.append(repo_backend / "static")
    candidates.append(repo_backend.parent / "frontend" / "dist")

    for cand in candidates:
        if cand.is_dir() and (cand / "index.html").is_file():
            return cand.resolve()
    return None


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(ops_router)
    if settings.enable_eval_api:
        app.include_router(eval_router)

    static_dir = _resolve_static_dir(settings.static_dir)
    if static_dir is not None:
        assets_dir = static_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            """Serve static files or SPA index.html; never swallow /api/* routes."""
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="Not found")
            if full_path:
                target = (static_dir / full_path).resolve()
                if target.is_relative_to(static_dir) and target.is_file():
                    return FileResponse(target)
            return FileResponse(static_dir / "index.html")

    return app


app = create_app()
