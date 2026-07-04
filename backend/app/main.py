"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import init_db
from app.routers import chat as chat_router
from app.routers import sessions as sessions_router
from app.routers import settings as settings_router
from app.routers import skills as skills_router
from app.routers import soul as soul_router
from app.skills.loader import ensure_builtin_skills, sync_local_skills

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()
    ensure_builtin_skills()
    stats = sync_local_skills()
    if any(v for v in stats.values()):
        logger.info("local skills sync: %s", stats)
    missing = settings.missing_keys()
    if missing:
        logger.warning(
            "Missing environment variables: %s. Some features will be disabled until you edit backend/.env.",
            ", ".join(missing),
        )
    yield


def _error(status_code: int, error: str, detail: str | list | dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": error, "detail": detail},
    )


def create_app() -> FastAPI:
    app = FastAPI(title="Personal Assistant", version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(HTTPException)
    async def http_exc_handler(_req: Request, exc: HTTPException):
        return _error(exc.status_code, exc.__class__.__name__, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def validation_exc_handler(_req: Request, exc: RequestValidationError):
        return _error(422, "ValidationError", exc.errors())

    @app.exception_handler(Exception)
    async def unhandled_exc_handler(_req: Request, exc: Exception):
        logger.exception("unhandled error")
        return _error(500, exc.__class__.__name__, str(exc))

    app.include_router(chat_router.router)
    app.include_router(sessions_router.router)
    app.include_router(settings_router.router)
    app.include_router(skills_router.router)
    app.include_router(soul_router.router)

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
