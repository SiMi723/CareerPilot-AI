"""Pydantic v2 schemas for jobs, search, ingestion, and saved jobs."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobBase(BaseModel):
    external_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=255)
    company: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=10)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    experience_requirements: str = ""
    min_experience_years: float | None = Field(default=None, ge=0.0, le=40.0)
    experience_level: str = "entry"
    category: str = "Software Engineering"
    location: str = "Remote"
    employment_type: str = "full-time"
    work_mode: str = "hybrid"
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str | None = None
    salary_text: str | None = None
    application_url: str = Field(min_length=1, max_length=512)
    posted_date: datetime | None = None
    source: str = "demo_csv"
    is_demo: bool = True


class JobOut(JobBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ingested_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int


class JobSearchFilters(BaseModel):
    role: str | None = None
    location: str | None = None
    experience_level: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    category: str | None = None
    excluded_categories: list[str] = Field(default_factory=list)


class JobSearchResultItem(BaseModel):
    job: JobOut
    semantic_score: float = Field(ge=0.0, le=1.0)
    keyword_score: float = Field(ge=0.0, le=1.0)
    skill_score: float = Field(ge=0.0, le=1.0)
    hybrid_score: float = Field(ge=0.0, le=1.0)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)


class JobSearchResponse(BaseModel):
    query: str
    mode: str
    total: int
    page: int
    page_size: int
    items: list[JobSearchResultItem]


class JobImportResponse(BaseModel):
    total_rows: int
    inserted: int
    updated: int
    skipped_duplicates: int
    embeddings_generated: int
    embeddings_reused: int
    errors: list[str] = Field(default_factory=list)


class SavedJobCreate(BaseModel):
    candidate_id: uuid.UUID
    job_id: uuid.UUID
    match_score: float | None = Field(default=None, ge=0.0, le=100.0)
    notes: str | None = Field(default=None, max_length=1000)


class SavedJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    job_id: uuid.UUID
    match_score: float | None = None
    notes: str | None = None
    saved_at: datetime
    job: JobOut
