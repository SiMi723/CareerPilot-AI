"""Persistent candidate preferences API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.candidate import Candidate
from app.schemas.candidate import CandidatePreferencesOut, CandidatePreferencesUpdate
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/api/v1/preferences", tags=["Preferences"])


def _ensure_candidate(db: Session, candidate_id: uuid.UUID) -> None:
    if db.get(Candidate, candidate_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")


@router.get("/{candidate_id}", response_model=CandidatePreferencesOut)
def get_preferences(
    candidate_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> CandidatePreferencesOut:
    _ensure_candidate(db, candidate_id)
    prefs = MemoryService().get_or_create_preferences(db, candidate_id)
    return CandidatePreferencesOut.model_validate(prefs)


@router.put("/{candidate_id}", response_model=CandidatePreferencesOut)
def update_preferences(
    candidate_id: uuid.UUID,
    payload: CandidatePreferencesUpdate,
    db: Session = Depends(get_db),
) -> CandidatePreferencesOut:
    _ensure_candidate(db, candidate_id)
    prefs = MemoryService().update_preferences(db, candidate_id, payload, source="user_ui")
    return CandidatePreferencesOut.model_validate(prefs)


@router.delete("/{candidate_id}", response_model=CandidatePreferencesOut)
def clear_preferences(
    candidate_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> CandidatePreferencesOut:
    _ensure_candidate(db, candidate_id)
    prefs = MemoryService().clear_preferences(db, candidate_id)
    return CandidatePreferencesOut.model_validate(prefs)
