"""Job, pgvector JobEmbedding, and SavedJob ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.db.base import Base, PortableJSON, PortableTSVector, PortableUUID, PortableVector


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


DEFAULT_EMBEDDING_DIM = get_settings().EMBEDDING_DIMENSION or 384


class Job(Base):
    """Job posting stored for hybrid semantic and structured search."""

    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_category_work_mode", "category", "work_mode"),
        Index("ix_jobs_employment_type", "employment_type"),
        Index("ix_jobs_location", "location"),
        Index("ix_jobs_experience_level", "experience_level"),
        Index("ix_jobs_content_hash", "content_hash"),
        Index(
            "ix_jobs_search_vector",
            "search_vector",
            postgresql_using="gin",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), primary_key=True, default=uuid.uuid4
    )
    external_id: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    preferred_skills: Mapped[list[str]] = mapped_column(
        PortableJSON(), default=list, nullable=False
    )
    experience_requirements: Mapped[str] = mapped_column(
        String(255), default="", nullable=False
    )
    min_experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    experience_level: Mapped[str] = mapped_column(
        String(64), default="entry", nullable=False
    )
    category: Mapped[str] = mapped_column(
        String(128), default="Software Engineering", nullable=False, index=True
    )
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    employment_type: Mapped[str] = mapped_column(
        String(64), default="full-time", nullable=False
    )
    work_mode: Mapped[str] = mapped_column(
        String(32), default="hybrid", nullable=False, index=True
    )
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    salary_text: Mapped[str | None] = mapped_column(String(128), nullable=True)
    application_url: Mapped[str] = mapped_column(String(512), nullable=False)
    posted_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source: Mapped[str] = mapped_column(String(64), default="demo_csv", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    search_text: Mapped[str] = mapped_column(Text, nullable=False)
    search_vector: Mapped[str | None] = mapped_column(PortableTSVector(), nullable=True)

    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    embedding_record: Mapped["JobEmbedding | None"] = relationship(
        back_populates="job",
        uselist=False,
        cascade="all, delete-orphan",
    )
    saved_entries: Mapped[list["SavedJob"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )


class JobEmbedding(Base):
    """Dense vector embedding for a job posting stored via pgvector."""

    __tablename__ = "job_embeddings"
    __table_args__ = (
        Index(
            "ix_job_embeddings_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), primary_key=True, default=uuid.uuid4
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    model_name: Mapped[str] = mapped_column(String(200), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    embedding: Mapped[list[float]] = mapped_column(
        PortableVector(DEFAULT_EMBEDDING_DIM), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    job: Mapped["Job"] = relationship(back_populates="embedding_record")


class SavedJob(Base):
    """Candidate shortlist entry."""

    __tablename__ = "saved_jobs"
    __table_args__ = (
        UniqueConstraint("candidate_id", "job_id", name="uq_saved_jobs_candidate_job"),
        Index("ix_saved_jobs_candidate_saved_at", "candidate_id", "saved_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), primary_key=True, default=uuid.uuid4
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    candidate: Mapped["Candidate"] = relationship(back_populates="saved_jobs")
    job: Mapped["Job"] = relationship(back_populates="saved_entries")
