"""Candidate profile and resume upload endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.rate_limit import limiter
from app.core.security import sanitize_single_line, sanitize_string_list
from app.db.session import get_db
from app.models.candidate import Candidate, CandidatePreference, CandidateProfile
from app.schemas.candidate import (
    CandidateCreate,
    CandidateOut,
    CandidateProfileUpdate,
    ResumeParseResponse,
)
from app.services.resume_parser import (
    ResumeValidationError,
    extract_text_from_resume_bytes,
    parse_resume_text,
)

router = APIRouter(prefix="/api/v1/candidates", tags=["Candidates"])


def compute_profile_completion(candidate: Candidate) -> int:
    profile = candidate.profile
    prefs = candidate.preferences
    checks = [
        bool(candidate.full_name),
        bool(candidate.email),
        bool(profile and profile.university),
        bool(profile and (profile.technical_skills or profile.programming_languages)),
        bool(profile and (profile.projects or profile.work_experience or profile.internship_experience)),
        bool(profile and profile.target_roles),
        bool(prefs and (prefs.preferred_locations or prefs.work_mode_preference)),
        bool(prefs and (prefs.employment_types or prefs.career_interests)),
    ]
    return int(round((sum(checks) / len(checks)) * 100))


def _to_candidate_out(candidate: Candidate) -> CandidateOut:
    out = CandidateOut.model_validate(candidate)
    out.profile_completion = compute_profile_completion(candidate)
    return out


def _get_candidate_full(db: Session, candidate_id: uuid.UUID) -> Candidate:
    candidate = db.scalars(
        select(Candidate)
        .options(joinedload(Candidate.profile), joinedload(Candidate.preferences))
        .where(Candidate.id == candidate_id)
    ).first()
    if candidate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")
    return candidate


@router.get("", response_model=list[CandidateOut])
def list_candidates(db: Session = Depends(get_db)) -> list[CandidateOut]:
    candidates = db.scalars(
        select(Candidate)
        .options(joinedload(Candidate.profile), joinedload(Candidate.preferences))
        .order_by(Candidate.created_at.asc())
        .limit(20)
    ).unique().all()
    return [_to_candidate_out(c) for c in candidates]


@router.post("", response_model=CandidateOut, status_code=status.HTTP_201_CREATED)
def create_candidate(payload: CandidateCreate, db: Session = Depends(get_db)) -> CandidateOut:
    candidate = Candidate(
        full_name=sanitize_single_line(payload.full_name, 200) if payload.full_name else None,
        email=str(payload.email) if payload.email else None,
    )
    db.add(candidate)
    db.flush()
    db.add(CandidateProfile(candidate_id=candidate.id))
    db.add(CandidatePreference(candidate_id=candidate.id))
    db.commit()
    return _to_candidate_out(_get_candidate_full(db, candidate.id))


@router.get("/{candidate_id}", response_model=CandidateOut)
def get_candidate(candidate_id: uuid.UUID, db: Session = Depends(get_db)) -> CandidateOut:
    return _to_candidate_out(_get_candidate_full(db, candidate_id))


@router.put("/{candidate_id}", response_model=CandidateOut)
def update_candidate_profile(
    candidate_id: uuid.UUID,
    payload: CandidateProfileUpdate,
    db: Session = Depends(get_db),
) -> CandidateOut:
    candidate = _get_candidate_full(db, candidate_id)
    if candidate.profile is None:
        candidate.profile = CandidateProfile(candidate_id=candidate.id)
        db.add(candidate.profile)

    if payload.full_name is not None:
        candidate.full_name = sanitize_single_line(payload.full_name, 200)
    if payload.email is not None:
        candidate.email = sanitize_single_line(payload.email, 255)

    profile = candidate.profile
    list_fields = {
        "technical_skills",
        "programming_languages",
        "frameworks_technologies",
        "domains_of_interest",
        "target_roles",
    }
    json_list_fields = {
        "education",
        "projects",
        "work_experience",
        "internship_experience",
        "research_experience",
    }
    scalar_fields = {
        "summary",
        "university",
        "graduation_year",
        "years_of_experience",
        "experience_level",
        "resume_source_filename",
    }

    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if value is None:
            continue
        if field in list_fields:
            setattr(profile, field, sanitize_string_list(value))
        elif field in json_list_fields:
            setattr(profile, field, value)
        elif field in scalar_fields:
            if isinstance(value, str):
                setattr(profile, field, sanitize_single_line(value, 2000 if field == "summary" else 255))
            else:
                setattr(profile, field, value)

    if payload.resume_source_filename:
        profile.resume_parsed_at = datetime.now(timezone.utc)

    db.commit()
    return _to_candidate_out(_get_candidate_full(db, candidate_id))


@router.post("/{candidate_id}/resume", response_model=ResumeParseResponse)
@limiter.limit("20/minute")
async def upload_and_parse_resume(
    request: Request,
    candidate_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ResumeParseResponse:
    """Extract and parse resume text in memory; requires candidate confirmation before saving."""
    _get_candidate_full(db, candidate_id)
    content = await file.read()
    filename = sanitize_single_line(file.filename or "resume.pdf", 200)

    try:
        extracted_text = extract_text_from_resume_bytes(filename, content)
    except ResumeValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    finally:
        # Privacy: drop raw bytes immediately; never persist raw resume files to disk
        del content

    parsed, method, fallback_used = parse_resume_text(extracted_text)

    return ResumeParseResponse(
        candidate_id=candidate_id,
        filename=filename,
        extracted_text_length=len(extracted_text),
        extraction_method=method,
        fallback_used=fallback_used,
        extracted_profile=parsed,
        requires_confirmation=True,
    )
