"""FastAPI application entrypoint for CareerPilot AI."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api import (
    agent,
    candidates,
    evaluation,
    jobs,
    preferences,
    recommendations,
    saved_jobs,
)
from app.core.config import configure_logging, get_settings
from app.core.rate_limit import limiter
from app.db.session import check_database_health, get_db
from app.models.job import Job, JobEmbedding
from app.services.embedding_service import get_embedding_service

configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info(
        "Starting %s (env=%s, gemini_configured=%s, embedding_model=%s)",
        settings.APP_NAME,
        settings.APP_ENV,
        settings.has_gemini_key,
        settings.EMBEDDING_MODEL,
    )
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="CareerPilot AI API",
        version="1.0.0",
        description=(
            "Personalized AI Career Agent featuring PDF/DOCX resume parsing, "
            "hybrid pgvector + PostgreSQL FTS retrieval, weighted ranking, "
            "Gemini tool calling, persistent PostgreSQL memory, and IR evaluation."
        ),
        lifespan=lifespan,
    )

    app.state.limiter = limiter

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Please wait briefly before retrying."},
        )

    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def timing_middleware(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        return response

    @app.get("/health", tags=["Health"])
    def health_check(db: Session = Depends(get_db)) -> dict:
        db_ok, db_detail = check_database_health(db)
        embedder = get_embedding_service()
        total_jobs = 0
        total_embeddings = 0
        if db_ok:
            try:
                total_jobs = int(db.scalar(select(func.count(Job.id))) or 0)
                total_embeddings = int(db.scalar(select(func.count(JobEmbedding.id))) or 0)
            except Exception:
                pass

        return {
            "status": "healthy" if db_ok else "degraded",
            "app": settings.APP_NAME,
            "database": {"connected": db_ok, "detail": db_detail},
            "llm": {
                "provider": "google-genai",
                "model": settings.GEMINI_MODEL,
                "configured": settings.has_gemini_key,
                "mode": "live_gemini" if settings.has_gemini_key else "deterministic_fallback",
            },
            "embeddings": {
                "model": embedder.model_name,
                "dimension": embedder.dimension,
                "fallback_active": embedder.is_fallback,
            },
            "inventory": {
                "jobs": total_jobs,
                "job_embeddings": total_embeddings,
            },
            "ranking_weights": settings.ranking_weights,
        }

    app.include_router(candidates.router)
    app.include_router(jobs.router)
    app.include_router(recommendations.router)
    app.include_router(preferences.router)
    app.include_router(agent.router)
    app.include_router(saved_jobs.router)
    app.include_router(evaluation.router)

    return app


app = create_app()
