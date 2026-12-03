"""Evaluation benchmark query and relevance judgment ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PortableJSON, PortableUUID


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EvaluationQuery(Base):
    """Benchmark query with synthetic candidate context for offline IR evaluation."""

    __tablename__ = "evaluation_queries"

    id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), primary_key=True, default=uuid.uuid4
    )
    query_key: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(128), nullable=False)
    candidate_context: Mapped[dict[str, Any]] = mapped_column(
        PortableJSON(), default=dict, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    judgments: Mapped[list["EvaluationJudgment"]] = relationship(
        back_populates="query",
        cascade="all, delete-orphan",
    )


class EvaluationJudgment(Base):
    """Manual relevance label (0-3) linking an EvaluationQuery to a Job."""

    __tablename__ = "evaluation_judgments"
    __table_args__ = (
        UniqueConstraint("query_id", "job_id", name="uq_eval_judgment_query_job"),
        Index("ix_eval_judgments_query_id", "query_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), primary_key=True, default=uuid.uuid4
    )
    query_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("evaluation_queries.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    relevance_grade: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    query: Mapped["EvaluationQuery"] = relationship(back_populates="judgments")
    job: Mapped["Job"] = relationship()
