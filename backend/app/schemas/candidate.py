"""Pydantic v2 schemas for candidates, resume extraction, profiles, and preferences."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EducationItem(BaseModel):
    degree: str | None = None
    field_of_study: str | None = None
    institution: str | None = None
    graduation_year: int | None = None
    gpa: str | None = None


class ProjectItem(BaseModel):
    name: str
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    url: str | None = None


class ExperienceItem(BaseModel):
    title: str
    organization: str | None = None
    duration: str | None = None
    description: str | None = None
    skills: list[str] = Field(default_factory=list)


class ResumeExtractionResult(BaseModel):
    """Structured resume extraction validated strictly by Pydantic."""

    full_name: str | None = None
    email: str | None = None
    summary: str | None = None
    university: str | None = None
    graduation_year: int | None = None
    education: list[EducationItem] = Field(default_factory=list)
    technical_skills: list[str] = Field(default_factory=list)
    programming_languages: list[str] = Field(default_factory=list)
    frameworks_technologies: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    work_experience: list[ExperienceItem] = Field(default_factory=list)
    internship_experience: list[ExperienceItem] = Field(default_factory=list)
    research_experience: list[ExperienceItem] = Field(default_factory=list)
    domains_of_interest: list[str] = Field(default_factory=list)
    target_roles: list[str] = Field(default_factory=list)
    years_of_experience: float | None = Field(default=None, ge=0.0, le=60.0)


class CandidateCreate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None


class CandidateProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=255)
    summary: str | None = None
    university: str | None = Field(default=None, max_length=255)
    graduation_year: int | None = Field(default=None, ge=1950, le=2040)
    years_of_experience: float | None = Field(default=None, ge=0.0, le=60.0)
    experience_level: str | None = Field(default=None, max_length=64)
    education: list[dict[str, Any]] | None = None
    technical_skills: list[str] | None = None
    programming_languages: list[str] | None = None
    frameworks_technologies: list[str] | None = None
    projects: list[dict[str, Any]] | None = None
    work_experience: list[dict[str, Any]] | None = None
    internship_experience: list[dict[str, Any]] | None = None
    research_experience: list[dict[str, Any]] | None = None
    domains_of_interest: list[str] | None = None
    target_roles: list[str] | None = None
    resume_source_filename: str | None = None
    confirm_profile: bool = True


class CandidatePreferencesUpdate(BaseModel):
    target_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    work_mode_preference: Literal["remote", "hybrid", "on-site", "any"] | None = None
    employment_types: list[str] | None = None
    preferred_industries: list[str] | None = None
    min_salary: int | None = Field(default=None, ge=0)
    excluded_categories: list[str] | None = None
    career_interests: list[str] | None = None
    additional_preferences: dict[str, Any] | None = None


class CandidatePreferencesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    target_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    work_mode_preference: str | None = None
    employment_types: list[str] = Field(default_factory=list)
    preferred_industries: list[str] = Field(default_factory=list)
    min_salary: int | None = None
    excluded_categories: list[str] = Field(default_factory=list)
    career_interests: list[str] = Field(default_factory=list)
    additional_preferences: dict[str, Any] = Field(default_factory=dict)
    preference_history: list[dict[str, Any]] = Field(default_factory=list)
    updated_at: datetime


class CandidateProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    summary: str | None = None
    university: str | None = None
    graduation_year: int | None = None
    years_of_experience: float | None = None
    experience_level: str | None = None
    education: list[dict[str, Any]] = Field(default_factory=list)
    technical_skills: list[str] = Field(default_factory=list)
    programming_languages: list[str] = Field(default_factory=list)
    frameworks_technologies: list[str] = Field(default_factory=list)
    projects: list[dict[str, Any]] = Field(default_factory=list)
    work_experience: list[dict[str, Any]] = Field(default_factory=list)
    internship_experience: list[dict[str, Any]] = Field(default_factory=list)
    research_experience: list[dict[str, Any]] = Field(default_factory=list)
    domains_of_interest: list[str] = Field(default_factory=list)
    target_roles: list[str] = Field(default_factory=list)
    resume_source_filename: str | None = None
    resume_parsed_at: datetime | None = None
    updated_at: datetime


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str | None = None
    email: str | None = None
    created_at: datetime
    updated_at: datetime
    profile: CandidateProfileOut | None = None
    preferences: CandidatePreferencesOut | None = None
    profile_completion: int = 0


class ResumeParseResponse(BaseModel):
    candidate_id: uuid.UUID
    filename: str
    extracted_text_length: int
    extraction_method: str
    fallback_used: bool
    extracted_profile: ResumeExtractionResult
    requires_confirmation: bool = True
