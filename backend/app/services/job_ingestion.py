"""Job ingestion pipeline: validation, normalization, deduplication, embedding, and DB storage."""

from __future__ import annotations

import csv
import hashlib
import io
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.security import sanitize_single_line, sanitize_string_list, sanitize_text, validate_external_url
from app.models.job import Job, JobEmbedding
from app.schemas.job import JobBase, JobImportResponse
from app.services.embedding_service import EmbeddingService, get_embedding_service

logger = logging.getLogger(__name__)

KNOWN_SKILL_PATTERNS = [
    "Python", "TypeScript", "JavaScript", "Java", "Go", "C++", "SQL", "PostgreSQL",
    "pgvector", "FastAPI", "Django", "Flask", "React", "Next.js", "Node.js",
    "Docker", "Kubernetes", "AWS", "GCP", "PyTorch", "TensorFlow", "Scikit-learn",
    "Hugging Face", "LangChain", "Sentence Transformers", "RAG", "LLM", "NLP",
    "Machine Learning", "Deep Learning", "Data Analytics", "Pandas", "NumPy",
    "Spark", "Airflow", "dbt", "Snowflake", "Redis", "GraphQL", "CI/CD",
]


def _parse_pipe_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return sanitize_string_list(str(v) for v in value)
    raw = str(value).strip()
    if not raw:
        return []
    parts = re.split(r"[|;,]", raw)
    return sanitize_string_list(parts)


def _extract_skills_from_text(text_val: str) -> list[str]:
    lowered = text_val.lower()
    found: list[str] = []
    for skill in KNOWN_SKILL_PATTERNS:
        pattern = r"(?<![a-z0-9])" + re.escape(skill.lower()) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            found.append(skill)
    return found


def build_job_search_text(job: JobBase | Job) -> str:
    """Build canonical searchable representation for embeddings and FTS."""
    req = ", ".join(job.required_skills or [])
    pref = ", ".join(job.preferred_skills or [])
    return (
        f"Title: {job.title}\n"
        f"Category: {job.category}\n"
        f"Company: {job.company}\n"
        f"Location: {job.location} ({job.work_mode}, {job.employment_type})\n"
        f"Experience: {job.experience_requirements} ({job.experience_level})\n"
        f"Required Skills: {req}\n"
        f"Preferred Skills: {pref}\n"
        f"Description: {job.description}"
    ).strip()


def compute_job_content_hash(search_text: str) -> str:
    """Deterministic SHA-256 hash to skip redundant embeddings on unchanged jobs."""
    return hashlib.sha256(search_text.encode("utf-8")).hexdigest()


def normalize_job_record(raw: dict[str, Any]) -> JobBase:
    """Validate and normalize a raw CSV or external API job dictionary."""
    external_id = sanitize_single_line(str(raw.get("external_id") or raw.get("job_id") or ""), 128)
    title = sanitize_single_line(str(raw.get("title") or ""), 255)
    company = sanitize_single_line(str(raw.get("company") or ""), 255)
    description = sanitize_text(str(raw.get("description") or ""), max_length=12000)
    if not external_id or not title or not company or len(description) < 10:
        raise ValueError("Missing required job fields (external_id, title, company, description).")

    req_skills = _parse_pipe_list(raw.get("required_skills"))
    if not req_skills:
        req_skills = _extract_skills_from_text(f"{title} {description}")
    pref_skills = _parse_pipe_list(raw.get("preferred_skills"))

    work_mode = sanitize_single_line(str(raw.get("work_mode") or "hybrid"), 32).lower()
    if work_mode not in {"remote", "hybrid", "on-site", "onsite"}:
        work_mode = "hybrid"
    if work_mode == "onsite":
        work_mode = "on-site"

    emp_type = sanitize_single_line(str(raw.get("employment_type") or "full-time"), 64).lower()
    if emp_type in {"intern", "internship"}:
        emp_type = "internship"
    elif emp_type in {"full time", "full-time", "fulltime"}:
        emp_type = "full-time"
    elif emp_type in {"part time", "part-time"}:
        emp_type = "part-time"

    exp_level = sanitize_single_line(str(raw.get("experience_level") or "entry"), 64).lower()
    if emp_type == "internship" and exp_level not in {"intern", "internship", "student"}:
        exp_level = "intern"

    min_exp_raw = raw.get("min_experience_years")
    min_exp: float | None = None
    if min_exp_raw not in (None, ""):
        min_exp = max(0.0, float(min_exp_raw))

    def _opt_int(val: Any) -> int | None:
        if val in (None, ""):
            return None
        return max(0, int(float(val)))

    posted_dt: datetime | None = None
    posted_raw = raw.get("posted_date")
    if posted_raw:
        try:
            posted_dt = datetime.fromisoformat(str(posted_raw).replace("Z", "+00:00"))
            if posted_dt.tzinfo is None:
                posted_dt = posted_dt.replace(tzinfo=timezone.utc)
        except ValueError:
            posted_dt = None

    app_url = validate_external_url(str(raw.get("application_url") or ""))
    if not app_url:
        app_url = f"https://demo.careerpilot.local/jobs/{external_id}"

    is_demo_raw = raw.get("is_demo", True)
    is_demo = (
        is_demo_raw
        if isinstance(is_demo_raw, bool)
        else str(is_demo_raw).strip().lower() not in {"false", "0", "no"}
    )

    return JobBase(
        external_id=external_id,
        title=title,
        company=company,
        description=description,
        required_skills=req_skills,
        preferred_skills=pref_skills,
        experience_requirements=sanitize_single_line(str(raw.get("experience_requirements") or ""), 255),
        min_experience_years=min_exp,
        experience_level=exp_level,
        category=sanitize_single_line(str(raw.get("category") or "Software Engineering"), 128),
        location=sanitize_single_line(str(raw.get("location") or "Remote"), 255),
        employment_type=emp_type,
        work_mode=work_mode,
        salary_min=_opt_int(raw.get("salary_min")),
        salary_max=_opt_int(raw.get("salary_max")),
        salary_currency=sanitize_single_line(str(raw.get("salary_currency") or ""), 16) or None,
        salary_text=sanitize_single_line(str(raw.get("salary_text") or ""), 128) or None,
        application_url=app_url,
        posted_date=posted_dt,
        source=sanitize_single_line(str(raw.get("source") or "demo_csv"), 64),
        is_demo=is_demo,
    )


class JobIngestionService:
    """Reusable pipeline for ingesting jobs from CSV or external API payloads."""

    def __init__(self, embedding_service: EmbeddingService | None = None) -> None:
        self.embedding_service = embedding_service or get_embedding_service()

    def ingest_csv_file(self, db: Session, csv_path: Path) -> JobImportResponse:
        with csv_path.open("r", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            return self.ingest_records(db, list(reader))

    def ingest_csv_bytes(self, db: Session, payload: bytes) -> JobImportResponse:
        text_stream = io.StringIO(payload.decode("utf-8-sig"))
        reader = csv.DictReader(text_stream)
        return self.ingest_records(db, list(reader))

    def ingest_records(self, db: Session, records: Iterable[dict[str, Any]]) -> JobImportResponse:
        rows = list(records)
        inserted = 0
        updated = 0
        skipped_duplicates = 0
        embeddings_reused = 0
        errors: list[str] = []

        seen_external_ids: set[str] = set()
        jobs_needing_embedding: list[tuple[Job, str, str]] = []

        existing_jobs_by_ext = {
            j.external_id: j
            for j in db.scalars(select(Job)).all()
        }

        for idx, raw in enumerate(rows, start=1):
            try:
                normalized = normalize_job_record(raw)
            except Exception as exc:
                errors.append(f"Row {idx}: {exc}")
                continue

            if normalized.external_id in seen_external_ids:
                skipped_duplicates += 1
                continue
            seen_external_ids.add(normalized.external_id)

            search_text = build_job_search_text(normalized)
            content_hash = compute_job_content_hash(search_text)

            existing = existing_jobs_by_ext.get(normalized.external_id)
            if existing is not None:
                if (
                    existing.content_hash == content_hash
                    and existing.embedding_record is not None
                    and existing.embedding_record.model_name == self.embedding_service.model_name
                ):
                    skipped_duplicates += 1
                    embeddings_reused += 1
                    continue

                # Update changed job
                for field, value in normalized.model_dump().items():
                    setattr(existing, field, value)
                existing.content_hash = content_hash
                existing.search_text = search_text
                db.flush()
                updated += 1
                if (
                    existing.embedding_record is None
                    or existing.embedding_record.content_hash != content_hash
                    or existing.embedding_record.model_name != self.embedding_service.model_name
                ):
                    jobs_needing_embedding.append((existing, search_text, content_hash))
                else:
                    embeddings_reused += 1
            else:
                job = Job(
                    **normalized.model_dump(),
                    content_hash=content_hash,
                    search_text=search_text,
                )
                db.add(job)
                db.flush()
                existing_jobs_by_ext[normalized.external_id] = job
                inserted += 1
                jobs_needing_embedding.append((job, search_text, content_hash))

        # Generate embeddings in batches for new or modified jobs
        embeddings_generated = 0
        if jobs_needing_embedding:
            texts = [item[1] for item in jobs_needing_embedding]
            vectors = self.embedding_service.embed_batch(texts)
            dim = self.embedding_service.dimension

            for (job, _, content_hash), vector in zip(jobs_needing_embedding, vectors):
                if job.embedding_record is not None:
                    job.embedding_record.embedding = vector
                    job.embedding_record.model_name = self.embedding_service.model_name
                    job.embedding_record.dimension = dim
                    job.embedding_record.content_hash = content_hash
                else:
                    db.add(
                        JobEmbedding(
                            job_id=job.id,
                            model_name=self.embedding_service.model_name,
                            dimension=dim,
                            content_hash=content_hash,
                            embedding=vector,
                        )
                    )
                embeddings_generated += 1

        # Update PostgreSQL tsvector column efficiently when running on PostgreSQL
        if db.bind and db.bind.dialect.name == "postgresql":
            db.execute(
                text(
                    "UPDATE jobs SET search_vector = to_tsvector('english', coalesce(title, '') || ' ' || "
                    "coalesce(category, '') || ' ' || coalesce(search_text, '')) "
                    "WHERE search_vector IS NULL OR id IN (SELECT id FROM jobs)"
                )
            )

        db.commit()

        return JobImportResponse(
            total_rows=len(rows),
            inserted=inserted,
            updated=updated,
            skipped_duplicates=skipped_duplicates,
            embeddings_generated=embeddings_generated,
            embeddings_reused=embeddings_reused,
            errors=errors,
        )
