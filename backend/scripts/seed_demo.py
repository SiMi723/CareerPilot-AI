"""Idempotent seeding script for demo candidate, demo jobs, embeddings, and evaluation queries."""

from __future__ import annotations

import logging
import sys
import uuid
from pathlib import Path

# Ensure backend root is on sys.path when executed directly
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.config import configure_logging, get_settings  # noqa: E402
from app.db.session import session_scope  # noqa: E402
from app.models.candidate import Candidate, CandidatePreference, CandidateProfile  # noqa: E402
from app.services.evaluation_service import EvaluationService  # noqa: E402
from app.services.job_ingestion import JobIngestionService  # noqa: E402

configure_logging()
logger = logging.getLogger(__name__)

DEMO_CANDIDATE_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


def seed_all() -> None:
    settings = get_settings()
    with session_scope() as db:
        # 1. Seed default single-user demo candidate if missing
        candidate = db.scalars(
            select(Candidate).where(Candidate.id == DEMO_CANDIDATE_ID)
        ).first()
        if candidate is None:
            candidate = Candidate(
                id=DEMO_CANDIDATE_ID,
                full_name="Aarav Mehta (Demo Profile)",
                email="aarav.mehta@demo.careerpilot.local",
            )
            db.add(candidate)
            db.flush()

            db.add(
                CandidateProfile(
                    candidate_id=candidate.id,
                    summary=(
                        "Final-year Computer Science undergraduate building LLM applications, "
                        "RAG pipelines, and FastAPI + PostgreSQL backend services."
                    ),
                    university="National Institute of Technology",
                    graduation_year=2026,
                    years_of_experience=0.5,
                    experience_level="intern",
                    education=[
                        {
                            "degree": "B.Tech in Computer Science & Engineering",
                            "institution": "National Institute of Technology",
                            "graduation_year": 2026,
                            "gpa": "8.9/10",
                        }
                    ],
                    technical_skills=[
                        "Python", "FastAPI", "PostgreSQL", "pgvector", "LLM", "RAG",
                        "Sentence Transformers", "Machine Learning", "Docker", "Git",
                    ],
                    programming_languages=["Python", "TypeScript", "SQL"],
                    frameworks_technologies=["FastAPI", "Next.js", "PyTorch", "PostgreSQL", "Docker"],
                    projects=[
                        {
                            "name": "DocuQuery RAG Assistant",
                            "description": "Hybrid vector + keyword document Q&A built with FastAPI and pgvector.",
                            "technologies": ["Python", "FastAPI", "pgvector", "Sentence Transformers"],
                        }
                    ],
                    internship_experience=[
                        {
                            "title": "Software & AI Engineering Intern",
                            "organization": "Campus Innovation Lab",
                            "duration": "3 months",
                            "description": "Built REST APIs and semantic retrieval prototypes in Python.",
                            "skills": ["Python", "FastAPI", "PostgreSQL"],
                        }
                    ],
                    domains_of_interest=["AI Engineering", "Backend Development", "NLP Engineering"],
                    target_roles=["AI Engineer", "Backend Engineer", "ML Intern"],
                )
            )
            db.add(
                CandidatePreference(
                    candidate_id=candidate.id,
                    target_roles=["AI Engineer", "Backend Engineer"],
                    preferred_locations=["Bangalore", "Remote"],
                    work_mode_preference="remote",
                    employment_types=["internship", "full-time"],
                    preferred_industries=["AI / ML", "Developer Tools"],
                    career_interests=["LLMs", "RAG", "Semantic Search"],
                )
            )
            db.commit()
            logger.info("Seeded default demo candidate %s", DEMO_CANDIDATE_ID)

        # 2. Ingest demo jobs CSV & generate embeddings
        demo_csv = settings.DATA_DIR / "demo_jobs.csv"
        if demo_csv.exists():
            res = JobIngestionService().ingest_csv_file(db, demo_csv)
            logger.info(
                "Job ingestion summary: total=%d inserted=%d updated=%d skipped=%d embeddings=%d reused=%d",
                res.total_rows,
                res.inserted,
                res.updated,
                res.skipped_duplicates,
                res.embeddings_generated,
                res.embeddings_reused,
            )

        # 3. Seed benchmark evaluation queries
        eval_json = settings.DATA_DIR / "evaluation_queries.json"
        if eval_json.exists():
            count = EvaluationService().seed_benchmark_from_file(db, eval_json)
            logger.info("Seeded %d evaluation benchmark queries", count)


if __name__ == "__main__":
    seed_all()
