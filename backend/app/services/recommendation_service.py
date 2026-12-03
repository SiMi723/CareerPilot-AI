"""Orchestrates candidate query construction, hybrid retrieval, and personalized ranking."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.candidate import Candidate
from app.schemas.job import JobSearchFilters
from app.schemas.recommendation import RecommendationResponse
from app.services.ranking_service import RankingService, collect_candidate_skills
from app.services.semantic_search import SemanticSearchService


def build_candidate_search_query(candidate: Candidate, user_query: str | None = None) -> str:
    """Construct rich semantic query text from profile, projects, preferences, and user input."""
    parts: list[str] = []
    if user_query and user_query.strip():
        parts.append(user_query.strip())

    profile = candidate.profile
    prefs = candidate.preferences

    if prefs:
        if prefs.target_roles:
            parts.append(f"Target roles: {', '.join(prefs.target_roles)}")
        if prefs.career_interests:
            parts.append(f"Career interests: {', '.join(prefs.career_interests)}")
        if prefs.preferred_locations:
            parts.append(f"Preferred locations: {', '.join(prefs.preferred_locations)}")
        if prefs.work_mode_preference and prefs.work_mode_preference != "any":
            parts.append(f"Work mode: {prefs.work_mode_preference}")
        if prefs.employment_types:
            parts.append(f"Employment types: {', '.join(prefs.employment_types)}")

    if profile:
        skills = collect_candidate_skills(profile)
        if skills:
            parts.append(f"Technical skills: {', '.join(skills[:25])}")
        if profile.target_roles:
            parts.append(f"Profile target roles: {', '.join(profile.target_roles)}")
        if profile.domains_of_interest:
            parts.append(f"Domains: {', '.join(profile.domains_of_interest)}")
        if profile.projects:
            proj_names = [
                p.get("name", "") for p in profile.projects[:4] if isinstance(p, dict) and p.get("name")
            ]
            if proj_names:
                parts.append(f"Projects: {', '.join(proj_names)}")
        if profile.summary:
            parts.append(profile.summary[:300])

    return " | ".join(parts) if parts else "software engineering early career jobs"


class RecommendationService:
    """High-level personalized recommendation pipeline."""

    def __init__(
        self,
        search_service: SemanticSearchService | None = None,
        ranking_service: RankingService | None = None,
    ) -> None:
        self.search_service = search_service or SemanticSearchService()
        self.ranking_service = ranking_service or RankingService()

    def recommend_for_candidate(
        self,
        db: Session,
        candidate_id: uuid.UUID,
        query: str | None = None,
        filters: JobSearchFilters | None = None,
        limit: int = 10,
        include_llm_explanations: bool = True,
    ) -> RecommendationResponse:
        candidate = db.scalars(
            select(Candidate)
            .options(joinedload(Candidate.profile), joinedload(Candidate.preferences))
            .where(Candidate.id == candidate_id)
        ).first()
        if candidate is None:
            raise ValueError(f"Candidate {candidate_id} not found.")

        effective_query = build_candidate_search_query(candidate, query)
        skills = collect_candidate_skills(candidate.profile)

        effective_filters = filters.model_copy() if filters else JobSearchFilters()
        if candidate.preferences:
            if not effective_filters.excluded_categories and candidate.preferences.excluded_categories:
                effective_filters.excluded_categories = list(candidate.preferences.excluded_categories)

        retrieved = self.search_service.retrieve(
            db=db,
            query=effective_query,
            candidate_skills=skills,
            filters=effective_filters,
            mode="hybrid",
            top_k=max(limit * 4, 40),
        )

        ranked = self.ranking_service.rank_candidates(
            candidates=retrieved,
            candidate=candidate,
            limit=limit,
            include_llm_explanations=include_llm_explanations,
        )

        return RecommendationResponse(
            candidate_id=candidate.id,
            query=query or effective_query,
            total_evaluated=len(retrieved),
            recommendations=ranked,
        )
