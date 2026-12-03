"""Pytest configuration and isolated test fixtures."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Disable external Gemini calls in deterministic unit test suite
os.environ["GEMINI_API_KEY"] = ""
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.embedding_service import EmbeddingService  # noqa: E402
from app.services.job_ingestion import JobIngestionService  # noqa: E402


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def fast_embedder() -> EmbeddingService:
    """Fast deterministic embedder for unit tests (avoids downloading 90MB weights during unit runs)."""
    svc = EmbeddingService(allow_fallback=True)
    svc._load_attempted = True
    svc._using_fallback = True
    svc._dimension = 384
    return svc


@pytest.fixture()
def sample_jobs_ingested(db_session: Session, fast_embedder: EmbeddingService) -> list[dict]:
    records = [
        {
            "external_id": "TEST-AI-001",
            "title": "AI Engineering Intern - LLM & RAG",
            "company": "AetherAI (DEMO)",
            "category": "AI Engineering",
            "description": "Build RAG pipelines, LLM function calling agents, and FastAPI services in Python.",
            "required_skills": "Python|LLM|RAG|FastAPI",
            "preferred_skills": "pgvector|Docker",
            "experience_requirements": "0-1 years",
            "experience_level": "intern",
            "location": "Bangalore, India",
            "employment_type": "internship",
            "work_mode": "remote",
            "application_url": "https://demo.careerpilot.local/apply/TEST-AI-001",
        },
        {
            "external_id": "TEST-BE-002",
            "title": "Backend Engineer - Python FastAPI",
            "company": "NovaStack (DEMO)",
            "category": "Backend Development",
            "description": "Design PostgreSQL schemas, REST APIs, and scalable Python FastAPI microservices.",
            "required_skills": "Python|FastAPI|PostgreSQL|Docker",
            "preferred_skills": "Redis|CI/CD",
            "experience_requirements": "0-2 years",
            "experience_level": "entry",
            "location": "Bangalore, India",
            "employment_type": "full-time",
            "work_mode": "hybrid",
            "application_url": "https://demo.careerpilot.local/apply/TEST-BE-002",
        },
        {
            "external_id": "TEST-DA-003",
            "title": "Data Analytics Intern",
            "company": "LumenFlow (DEMO)",
            "category": "Data Analytics",
            "description": "Create SQL reporting queries, Snowflake models, and product funnels.",
            "required_skills": "SQL|Snowflake|Data Analytics",
            "preferred_skills": "dbt|Pandas",
            "experience_requirements": "Student",
            "experience_level": "intern",
            "location": "Pune, India",
            "employment_type": "internship",
            "work_mode": "on-site",
            "application_url": "https://demo.careerpilot.local/apply/TEST-DA-003",
        },
        {
            "external_id": "TEST-NLP-004",
            "title": "NLP Engineer - Semantic Retrieval",
            "company": "SynapseSearch (DEMO)",
            "category": "NLP Engineering",
            "description": "Train Sentence Transformers and optimize semantic search with pgvector.",
            "required_skills": "Python|NLP|Sentence Transformers|PyTorch",
            "preferred_skills": "Hugging Face|pgvector",
            "experience_requirements": "0-2 years",
            "experience_level": "entry",
            "location": "Remote",
            "employment_type": "full-time",
            "work_mode": "remote",
            "application_url": "https://demo.careerpilot.local/apply/TEST-NLP-004",
        },
    ]
    JobIngestionService(embedding_service=fast_embedder).ingest_records(db_session, records)
    return records
