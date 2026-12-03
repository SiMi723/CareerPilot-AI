"""Saved jobs shortlist API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import sanitize_single_line
from app.db.session import get_db
from app.models.candidate import Candidate
from app.models.job import Job, SavedJob
from app.schemas.job import SavedJobCreate, SavedJobOut

router = APIRouter(prefix="/api/v1/saved-jobs", tags=["Saved Jobs"])


@router.post("", response_model=SavedJobOut, status_code=status.HTTP_201_CREATED)
def save_job(payload: SavedJobCreate, db: Session = Depends(get_db)) -> SavedJobOut:
    if db.get(Candidate, payload.candidate_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")
    if db.get(Job, payload.job_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    existing = db.scalars(
        select(SavedJob)
        .options(joinedload(SavedJob.job))
        .where(
            SavedJob.candidate_id == payload.candidate_id,
            SavedJob.job_id == payload.job_id,
        )
    ).first()
    if existing is not None:
        return SavedJobOut.model_validate(existing)

    saved = SavedJob(
        candidate_id=payload.candidate_id,
        job_id=payload.job_id,
        match_score=payload.match_score,
        notes=sanitize_single_line(payload.notes, 1000) if payload.notes else None,
    )
    db.add(saved)
    db.commit()

    hydrated = db.scalars(
        select(SavedJob).options(joinedload(SavedJob.job)).where(SavedJob.id == saved.id)
    ).first()
    return SavedJobOut.model_validate(hydrated)


@router.get("/{candidate_id}", response_model=list[SavedJobOut])
def list_saved_jobs(candidate_id: uuid.UUID, db: Session = Depends(get_db)) -> list[SavedJobOut]:
    rows = db.scalars(
        select(SavedJob)
        .options(joinedload(SavedJob.job))
        .where(SavedJob.candidate_id == candidate_id)
        .order_by(SavedJob.saved_at.desc())
    ).all()
    return [SavedJobOut.model_validate(r) for r in rows]


@router.delete("/{saved_job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_job(saved_job_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    saved = db.get(SavedJob, saved_job_id)
    if saved is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved job not found")
    db.delete(saved)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
