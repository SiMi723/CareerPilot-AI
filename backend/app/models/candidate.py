"""Candidate, profile, and persistent preference ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PortableJSON, PortableUUID


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Candidate(Base):
    """Core candidate identity entity."""

    __tablename__ = "candidates"

    id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), primary_key=True, default=uuid.uuid4
    )
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    profile: Mapped["CandidateProfile | None"] = relationship(
        back_populates="candidate",
        uselist=False,
        cascade="all, delete-orphan",
    )
    preferences: Mapped["CandidatePreference | None"] = relationship(
        back_populates="candidate",
        uselist=False,
        cascade="all, delete-orphan",
    )
    saved_jobs: Mapped[list["SavedJob"]] = relationship(
        back_populates="candidate",
        cascade="all, delete-orphan",
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="candidate",
        cascade="all, delete-orphan",
    )


class CandidateProfile(Base):
    """Structured candidate background extracted from resume and edited by user."""

    __tablename__ = "candidate_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), primary_key=True, default=uuid.uuid4
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("candidates.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    university: Mapped[str | None] = mapped_column(String(255), nullable=True)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    years_of_experience: Mapped[float | None] = mapped_column(Float, nullable=True)
    experience_level: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )

    education: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    technical_skills: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    programming_languages: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    frameworks_technologies: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    projects: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    work_experience: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    internship_experience: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    research_experience: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    domains_of_interest: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    target_roles: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )

    resume_source_filename: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    resume_parsed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    candidate: Mapped["Candidate"] = relationship(back_populates="profile")


class CandidatePreference(Base):
    """Persistent career preferences remembered across conversations and sessions."""

    __tablename__ = "candidate_preferences"
    __table_args__ = (
        Index("ix_candidate_preferences_candidate_id", "candidate_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), primary_key=True, default=uuid.uuid4
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("candidates.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    target_roles: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    preferred_locations: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    work_mode_preference: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    employment_types: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    preferred_industries: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    min_salary: Mapped[int | None] = mapped_column(Integer, nullable=True)
    excluded_categories: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    career_interests: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    additional_preferences: Mapped[dict[str, Any]] = mapped_column(
        PortableJSON(), default=dict, nullable=False
    )
    preference_history: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    candidate: Mapped["Candidate"] = relationship(back_populates="preferences")
