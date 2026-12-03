"""Hybrid semantic search engine using pgvector cosine similarity, PostgreSQL FTS, skill matching, and RRF."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Iterable

from sqlalchemy import Select, func, or_, select, text
from sqlalchemy.orm import Session, joinedload

from app.core.security import sanitize_single_line
from app.models.job import Job, JobEmbedding
from app.schemas.job import JobOut, JobSearchFilters, JobSearchResponse, JobSearchResultItem
from app.services.embedding_service import EmbeddingService, get_embedding_service

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(r"[a-z0-9+#.]{2,}")
RRF_K = 60


@dataclass
class RetrievalCandidate:
    job: Job
    semantic_score: float
    keyword_score: float
    skill_score: float
    hybrid_score: float
    matched_skills: list[str]
    missing_skills: list[str]


def _tokenize(text_val: str) -> set[str]:
    return set(TOKEN_RE.findall((text_val or "").lower()))


def _compute_skill_match(
    candidate_skills: Iterable[str],
    job: Job,
    query_tokens: set[str],
) -> tuple[float, list[str], list[str]]:
    cand_norm = {s.strip().lower(): s.strip() for s in candidate_skills if s and s.strip()}
    req = list(job.required_skills or [])
    pref = list(job.preferred_skills or [])

    if not req and not pref:
        return 0.0, [], []

    matched: list[str] = []
    missing: list[str] = []

    for skill in req:
        sl = skill.strip().lower()
        if sl in cand_norm or any(tok == sl or sl in tok for tok in query_tokens):
            matched.append(skill)
        else:
            missing.append(skill)

    pref_hits = 0
    for skill in pref:
        sl = skill.strip().lower()
        if sl in cand_norm or any(tok == sl for tok in query_tokens):
            pref_hits += 1
            if skill not in matched:
                matched.append(skill)

    req_ratio = len([s for s in req if s in matched]) / max(1, len(req))
    pref_ratio = pref_hits / max(1, len(pref)) if pref else 0.0
    score = min(1.0, 0.8 * req_ratio + 0.2 * pref_ratio)
    return round(score, 4), matched, missing


def _apply_structured_filters(stmt: Select, filters: JobSearchFilters | None) -> Select:
    if not filters:
        return stmt

    if filters.work_mode and filters.work_mode.lower() != "any":
        stmt = stmt.where(func.lower(Job.work_mode) == filters.work_mode.strip().lower())

    if filters.employment_type and filters.employment_type.lower() != "any":
        stmt = stmt.where(
            func.lower(Job.employment_type) == filters.employment_type.strip().lower()
        )

    if filters.experience_level and filters.experience_level.lower() != "any":
        stmt = stmt.where(
            func.lower(Job.experience_level) == filters.experience_level.strip().lower()
        )

    if filters.category:
        stmt = stmt.where(Job.category.ilike(f"%{filters.category.strip()}%"))

    if filters.location and filters.location.lower() != "any":
        loc = filters.location.strip()
        if loc.lower() == "remote":
            stmt = stmt.where(
                or_(
                    func.lower(Job.work_mode) == "remote",
                    Job.location.ilike("%remote%"),
                )
            )
        else:
            stmt = stmt.where(
                or_(
                    Job.location.ilike(f"%{loc}%"),
                    func.lower(Job.work_mode) == "remote",
                )
            )

    if filters.role:
        role_q = filters.role.strip()
        stmt = stmt.where(
            or_(
                Job.title.ilike(f"%{role_q}%"),
                Job.category.ilike(f"%{role_q}%"),
                Job.description.ilike(f"%{role_q}%"),
            )
        )

    if filters.excluded_categories:
        for cat in filters.excluded_categories:
            if cat and cat.strip():
                stmt = stmt.where(~Job.category.ilike(f"%{cat.strip()}%"))

    return stmt


class SemanticSearchService:
    """Performs dense pgvector, PostgreSQL FTS, skill-based, and RRF hybrid search."""

    def __init__(self, embedding_service: EmbeddingService | None = None) -> None:
        self.embedding_service = embedding_service or get_embedding_service()

    def retrieve(
        self,
        db: Session,
        query: str,
        candidate_skills: Iterable[str] = (),
        filters: JobSearchFilters | None = None,
        mode: str = "hybrid",
        top_k: int = 40,
    ) -> list[RetrievalCandidate]:
        cleaned_query = sanitize_single_line(query, max_length=1000) or "software engineering"
        query_tokens = _tokenize(cleaned_query)
        cand_skills_list = list(candidate_skills)
        is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"

        base_stmt = (
            select(Job)
            .options(joinedload(Job.embedding_record))
        )
        base_stmt = _apply_structured_filters(base_stmt, filters)
        filtered_jobs = list(db.scalars(base_stmt).unique().all())

        # Optional required_skills filter (case-insensitive substring match)
        if filters and filters.required_skills:
            req_filter = [s.strip().lower() for s in filters.required_skills if s.strip()]
            filtered_jobs = [
                job
                for job in filtered_jobs
                if all(
                    any(rf in js.lower() for js in (job.required_skills or []) + (job.preferred_skills or []))
                    or rf in job.search_text.lower()
                    for rf in req_filter
                )
            ]

        if not filtered_jobs:
            return []

        job_by_id = {job.id: job for job in filtered_jobs}
        allowed_ids = set(job_by_id.keys())

        # 1. Dense Vector Similarity Scores
        semantic_scores: dict = {jid: 0.0 for jid in allowed_ids}
        if mode in {"semantic", "hybrid"}:
            query_vec = self.embedding_service.embed_text(cleaned_query)
            if is_pg:
                distance_expr = JobEmbedding.embedding.cosine_distance(query_vec).label("dist")
                vec_stmt = (
                    select(JobEmbedding.job_id, distance_expr)
                    .where(JobEmbedding.job_id.in_(list(allowed_ids)))
                    .order_by(distance_expr)
                    .limit(max(top_k * 2, 60))
                )
                for jid, dist in db.execute(vec_stmt).all():
                    # cosine_distance = 1 - cosine_similarity -> similarity in [0, 1]
                    sim = max(0.0, min(1.0, 1.0 - float(dist)))
                    semantic_scores[jid] = sim
            else:
                for jid, job in job_by_id.items():
                    if job.embedding_record and job.embedding_record.embedding:
                        semantic_scores[jid] = self.embedding_service.cosine_similarity(
                            query_vec, job.embedding_record.embedding
                        )

        # 2. Keyword / PostgreSQL Full-Text Search Scores
        keyword_scores: dict = {jid: 0.0 for jid in allowed_ids}
        if mode in {"keyword", "hybrid"}:
            if is_pg and cleaned_query.strip():
                ts_query = func.plainto_tsquery("english", cleaned_query)
                rank_expr = func.ts_rank_cd(Job.search_vector, ts_query).label("fts_rank")
                fts_stmt = (
                    select(Job.id, rank_expr)
                    .where(Job.id.in_(list(allowed_ids)))
                    .where(Job.search_vector.op("@@")(ts_query))
                    .order_by(rank_expr.desc())
                    .limit(max(top_k * 2, 60))
                )
                fts_rows = db.execute(fts_stmt).all()
                max_rank = max((float(r[1]) for r in fts_rows), default=0.0)
                for jid, raw_rank in fts_rows:
                    keyword_scores[jid] = (
                        min(1.0, float(raw_rank) / max_rank) if max_rank > 0 else 0.0
                    )

            # Supplement / fallback with lexical token overlap for queries where stemming/FTS is sparse
            for jid, job in job_by_id.items():
                if keyword_scores[jid] > 0:
                    continue
                doc_tokens = _tokenize(f"{job.title} {job.category} {job.search_text}")
                if query_tokens and doc_tokens:
                    title_tokens = _tokenize(f"{job.title} {' '.join(job.required_skills or [])}")
                    title_overlap = len(query_tokens & title_tokens) / max(1, len(query_tokens))
                    body_overlap = len(query_tokens & doc_tokens) / max(1, len(query_tokens))
                    keyword_scores[jid] = round(min(1.0, 0.65 * title_overlap + 0.35 * body_overlap), 4)

        # 3. Skill Overlap Scores
        skill_scores: dict = {}
        matched_map: dict = {}
        missing_map: dict = {}
        for jid, job in job_by_id.items():
            s_score, matched, missing = _compute_skill_match(cand_skills_list, job, query_tokens)
            skill_scores[jid] = s_score
            matched_map[jid] = matched
            missing_map[jid] = missing

        # 4. Compute ranks & Reciprocal Rank Fusion (RRF)
        def _rank_map(score_dict: dict) -> dict:
            ordered = sorted(score_dict.items(), key=lambda x: x[1], reverse=True)
            return {jid: idx for idx, (jid, _) in enumerate(ordered, start=1)}

        vec_ranks = _rank_map(semantic_scores)
        kw_ranks = _rank_map(keyword_scores)
        skill_ranks = _rank_map(skill_scores)

        # Maximum possible RRF score when ranked #1 in all channels
        if mode == "keyword":
            final_scores = {jid: keyword_scores[jid] for jid in allowed_ids}
        elif mode == "semantic":
            final_scores = {jid: semantic_scores[jid] for jid in allowed_ids}
        else:
            max_rrf = (0.50 / (RRF_K + 1)) + (0.30 / (RRF_K + 1)) + (0.20 / (RRF_K + 1))
            final_scores = {}
            for jid in allowed_ids:
                rrf = (
                    (0.50 / (RRF_K + vec_ranks[jid]))
                    + (0.30 / (RRF_K + kw_ranks[jid]))
                    + (0.20 / (RRF_K + skill_ranks[jid]))
                )
                # Blend normalized RRF with continuous score signal for smooth tie-breaking
                rrf_norm = rrf / max_rrf
                continuous = (
                    0.50 * semantic_scores[jid]
                    + 0.30 * keyword_scores[jid]
                    + 0.20 * skill_scores[jid]
                )
                final_scores[jid] = round(min(1.0, 0.55 * rrf_norm + 0.45 * continuous), 4)

        ordered_ids = sorted(allowed_ids, key=lambda jid: final_scores[jid], reverse=True)[:top_k]
        return [
            RetrievalCandidate(
                job=job_by_id[jid],
                semantic_score=round(semantic_scores[jid], 4),
                keyword_score=round(keyword_scores[jid], 4),
                skill_score=round(skill_scores[jid], 4),
                hybrid_score=round(final_scores[jid], 4),
                matched_skills=matched_map[jid],
                missing_skills=missing_map[jid],
            )
            for jid in ordered_ids
        ]

    def search_paginated(
        self,
        db: Session,
        query: str,
        candidate_skills: Iterable[str] = (),
        filters: JobSearchFilters | None = None,
        mode: str = "hybrid",
        page: int = 1,
        page_size: int = 20,
    ) -> JobSearchResponse:
        all_candidates = self.retrieve(
            db=db,
            query=query,
            candidate_skills=candidate_skills,
            filters=filters,
            mode=mode,
            top_k=200,
        )
        total = len(all_candidates)
        start = (page - 1) * page_size
        end = start + page_size
        slice_items = all_candidates[start:end]

        return JobSearchResponse(
            query=query,
            mode=mode,
            total=total,
            page=page,
            page_size=page_size,
            items=[
                JobSearchResultItem(
                    job=JobOut.model_validate(c.job),
                    semantic_score=c.semantic_score,
                    keyword_score=c.keyword_score,
                    skill_score=c.skill_score,
                    hybrid_score=c.hybrid_score,
                    matched_skills=c.matched_skills,
                    missing_skills=c.missing_skills,
                )
                for c in slice_items
            ],
        )
