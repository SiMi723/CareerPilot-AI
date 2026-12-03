"""Job listing, CSV import, and hybrid semantic search endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.job import Job
from app.schemas.job import (
    JobImportResponse,
    JobListResponse,
    JobOut,
    JobSearchFilters,
    JobSearchResponse,
)
from app.services.job_ingestion import JobIngestionService
from app.services.semantic_search import SemanticSearchService

router = APIRouter(prefix="/api/v1/jobs", tags=["Jobs"])


@router.get("", response_model=JobListResponse)
def list_jobs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    category: str | None = None,
    work_mode: str | None = None,
    employment_type: str | None = None,
    experience_level: str | None = None,
    location: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
) -> JobListResponse:
    stmt = select(Job)
    if category:
        stmt = stmt.where(Job.category.ilike(f"%{category.strip()}%"))
    if work_mode and work_mode.lower() != "any":
        stmt = stmt.where(func.lower(Job.work_mode) == work_mode.strip().lower())
    if employment_type and employment_type.lower() != "any":
        stmt = stmt.where(func.lower(Job.employment_type) == employment_type.strip().lower())
    if experience_level and experience_level.lower() != "any":
        stmt = stmt.where(func.lower(Job.experience_level) == experience_level.strip().lower())
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()}%"))
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(or_(Job.title.ilike(term), Job.company.ilike(term), Job.description.ilike(term)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    jobs = db.scalars(
        stmt.order_by(Job.ingested_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return JobListResponse(
        items=[JobOut.model_validate(j) for j in jobs],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.get("/search", response_model=JobSearchResponse)
def search_jobs(
    q: str = Query(default="software engineer", min_length=1, max_length=500),
    mode: str = Query(default="hybrid", pattern="^(hybrid|semantic|keyword)$"),
    role: str | None = None,
    location: str | None = None,
    experience_level: str | None = None,
    employment_type: str | None = None,
    work_mode: str | None = None,
    category: str | None = None,
    required_skills: str | None = Query(default=None, description="Comma-separated skills"),
    candidate_skills: str | None = Query(default=None, description="Comma-separated candidate skills"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> JobSearchResponse:
    req_skill_list = (
        [s.strip() for s in required_skills.split(",") if s.strip()] if required_skills else []
    )
    cand_skill_list = (
        [s.strip() for s in candidate_skills.split(",") if s.strip()] if candidate_skills else []
    )
    filters = JobSearchFilters(
        role=role,
        location=location,
        experience_level=experience_level,
        employment_type=employment_type,
        work_mode=work_mode,
        category=category,
        required_skills=req_skill_list,
    )
    service = SemanticSearchService()
    return service.search_paginated(
        db=db,
        query=q,
        candidate_skills=cand_skill_list,
        filters=filters,
        mode=mode,
        page=page,
        page_size=page_size,
    )


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: uuid.UUID, db: Session = Depends(get_db)) -> JobOut:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return JobOut.model_validate(job)


@router.post("/import", response_model=JobImportResponse)
async def import_jobs_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> JobImportResponse:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only UTF-8 CSV files (.csv) are accepted for batch import.",
        )
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file exceeds 10 MB limit.",
        )
    service = JobIngestionService()
    return service.ingest_csv_bytes(db, content)
