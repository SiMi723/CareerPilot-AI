"""Pydantic v2 schemas for personalized recommendations and explainability."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field

from app.schemas.job import JobOut, JobSearchFilters


class RecommendationRequest(BaseModel):
    candidate_id: uuid.UUID
    query: str | None = None
    filters: JobSearchFilters | None = None
    limit: int = Field(default=10, ge=1, le=50)
    include_llm_explanations: bool = True


class ScoreBreakdown(BaseModel):
    semantic_similarity: float = Field(ge=0.0, le=1.0)
    skill_overlap: float = Field(ge=0.0, le=1.0)
    keyword_relevance: float = Field(ge=0.0, le=1.0)
    preference_compatibility: float = Field(ge=0.0, le=1.0)
    weights_used: dict[str, float]


class RecommendedJobOut(BaseModel):
    job: JobOut
    match_score: float = Field(
        ge=0.0,
        le=100.0,
        description="Heuristic relevance score (0-100), not a hiring probability.",
    )
    score_breakdown: ScoreBreakdown
    matching_skills: list[str] = Field(default_factory=list)
    missing_required_skills: list[str] = Field(default_factory=list)
    relevant_experience: list[str] = Field(default_factory=list)
    location_compatibility: str
    why_suitable: str
    potential_gaps: str
    explanation_source: str = "grounded_deterministic"


class RecommendationResponse(BaseModel):
    candidate_id: uuid.UUID
    query: str
    score_disclaimer: str = (
        "Match score is a heuristic relevance metric (0-100) combining semantic similarity, "
        "skill overlap, keyword relevance, and preference fit. It is not a hiring probability."
    )
    total_evaluated: int
    recommendations: list[RecommendedJobOut]
