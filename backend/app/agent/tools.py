"""Validated backend tools and Gemini function declarations for the CareerPilot AI agent."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import sanitize_single_line, sanitize_string_list
from app.models.candidate import Candidate
from app.models.job import Job, SavedJob
from app.schemas.agent import AgentJobRecommendationItem, ToolExecutionRecord
from app.schemas.job import JobSearchFilters
from app.services.memory_service import ALLOWED_PREFERENCE_FIELDS, MemoryService
from app.services.ranking_service import (
    RankingService,
    build_grounded_explanation,
    collect_candidate_skills,
    compute_preference_compatibility,
    extract_relevant_experience,
)
from app.services.recommendation_service import RecommendationService
from app.services.resume_parser import parse_resume_text
from app.services.semantic_search import RetrievalCandidate, SemanticSearchService

logger = logging.getLogger(__name__)


# ---- Tool Argument Validation Schemas ----

class ParseResumeArgs(BaseModel):
    resume_text: str = Field(min_length=20, max_length=35000)


class SearchJobsArgs(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    location: str | None = None
    work_mode: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    required_skills: list[str] | None = None
    limit: int = Field(default=8, ge=1, le=20)


class GetJobDetailsArgs(BaseModel):
    job_id: str = Field(min_length=1, max_length=128)


class UpdatePreferencesArgs(BaseModel):
    preference_field: str
    new_value: Any


class RecommendJobsArgs(BaseModel):
    query: str | None = None
    location: str | None = None
    work_mode: str | None = None
    employment_type: str | None = None
    limit: int = Field(default=6, ge=1, le=15)


class SaveJobArgs(BaseModel):
    job_id: str = Field(min_length=1, max_length=128)
    notes: str | None = Field(default=None, max_length=500)


class ExplainMatchArgs(BaseModel):
    job_id: str = Field(min_length=1, max_length=128)


class AgentToolExecutor:
    """Executes strictly validated backend tools bound to a DB session and candidate_id."""

    def __init__(self, db: Session, candidate_id: uuid.UUID) -> None:
        self.db = db
        self.candidate_id = candidate_id
        self.memory_service = MemoryService()
        self.search_service = SemanticSearchService()
        self.ranking_service = RankingService()
        self.recommendation_service = RecommendationService(
            search_service=self.search_service,
            ranking_service=self.ranking_service,
        )
        self.execution_records: list[ToolExecutionRecord] = []
        self.collected_recommendations: dict[str, AgentJobRecommendationItem] = {}

    def _resolve_job(self, job_id_or_ext: str) -> Job | None:
        raw = job_id_or_ext.strip()
        try:
            parsed_uuid = uuid.UUID(raw)
            job = self.db.get(Job, parsed_uuid)
            if job is not None:
                return job
        except ValueError:
            pass
        return self.db.scalars(select(Job).where(Job.external_id == raw)).first()

    # ---- Tool 1: parse_resume ----
    def parse_resume(self, args: dict[str, Any]) -> dict[str, Any]:
        validated = ParseResumeArgs.model_validate(args)
        extracted, method, fallback_used = parse_resume_text(validated.resume_text)
        return {
            "status": "success",
            "extraction_method": method,
            "fallback_used": fallback_used,
            "extracted_profile": extracted.model_dump(),
        }

    # ---- Tool 2: search_jobs ----
    def search_jobs(self, args: dict[str, Any]) -> dict[str, Any]:
        validated = SearchJobsArgs.model_validate(args)
        candidate = self.db.scalars(
            select(Candidate)
            .options(joinedload(Candidate.profile), joinedload(Candidate.preferences))
            .where(Candidate.id == self.candidate_id)
        ).first()
        skills = collect_candidate_skills(candidate.profile) if candidate else []
        filters = JobSearchFilters(
            location=validated.location,
            work_mode=validated.work_mode,
            employment_type=validated.employment_type,
            experience_level=validated.experience_level,
            required_skills=validated.required_skills or [],
        )
        retrieved = self.search_service.retrieve(
            db=self.db,
            query=validated.query,
            candidate_skills=skills,
            filters=filters,
            mode="hybrid",
            top_k=validated.limit,
        )
        ranked = self.ranking_service.rank_candidates(
            candidates=retrieved,
            candidate=candidate,
            limit=validated.limit,
            include_llm_explanations=False,
        )
        items = []
        for rec in ranked:
            item = AgentJobRecommendationItem(
                job_id=str(rec.job.id),
                title=rec.job.title,
                company=rec.job.company,
                location=rec.job.location,
                work_mode=rec.job.work_mode,
                employment_type=rec.job.employment_type,
                application_url=rec.job.application_url,
                salary_text=rec.job.salary_text or "Unavailable",
                match_score=rec.match_score,
                matching_skills=rec.matching_skills,
                missing_skills=rec.missing_required_skills,
                reason=rec.why_suitable,
                gap_summary=rec.potential_gaps,
                is_demo=rec.job.is_demo,
            )
            self.collected_recommendations[item.job_id] = item
            items.append(item.model_dump())

        return {"status": "success", "count": len(items), "jobs": items}

    # ---- Tool 3: get_job_details ----
    def get_job_details(self, args: dict[str, Any]) -> dict[str, Any]:
        validated = GetJobDetailsArgs.model_validate(args)
        job = self._resolve_job(validated.job_id)
        if job is None:
            return {"status": "not_found", "error": f"Job '{validated.job_id}' does not exist."}
        return {
            "status": "success",
            "job": {
                "job_id": str(job.id),
                "external_id": job.external_id,
                "title": job.title,
                "company": job.company,
                "category": job.category,
                "location": job.location,
                "work_mode": job.work_mode,
                "employment_type": job.employment_type,
                "experience_level": job.experience_level,
                "experience_requirements": job.experience_requirements or "Unavailable",
                "required_skills": job.required_skills,
                "preferred_skills": job.preferred_skills,
                "salary_text": job.salary_text or "Unavailable",
                "application_url": job.application_url,
                "posted_date": job.posted_date.isoformat() if job.posted_date else "Unavailable",
                "description": job.description,
                "is_demo": job.is_demo,
            },
        }

    # ---- Tool 4: update_preferences ----
    def update_preferences(self, args: dict[str, Any]) -> dict[str, Any]:
        validated = UpdatePreferencesArgs.model_validate(args)
        field = validated.preference_field.strip()
        if field not in ALLOWED_PREFERENCE_FIELDS:
            return {
                "status": "error",
                "error": f"Invalid preference_field '{field}'. Allowed: {sorted(ALLOWED_PREFERENCE_FIELDS)}",
            }

        value = validated.new_value
        list_fields = {
            "target_roles",
            "preferred_locations",
            "employment_types",
            "preferred_industries",
            "excluded_categories",
            "career_interests",
        }
        if field in list_fields:
            if isinstance(value, str):
                value = sanitize_string_list([v.strip() for v in value.split(",")])
            elif isinstance(value, list):
                value = sanitize_string_list(str(v) for v in value)
            else:
                return {"status": "error", "error": f"Field '{field}' expects a list of strings."}
        elif field == "work_mode_preference":
            mode = sanitize_single_line(str(value), 32).lower()
            if mode not in {"remote", "hybrid", "on-site", "any"}:
                return {
                    "status": "error",
                    "error": "work_mode_preference must be one of: remote, hybrid, on-site, any.",
                }
            value = mode
        elif field == "min_salary":
            value = int(value) if value is not None else None
        elif field == "additional_preferences" and not isinstance(value, dict):
            value = {"note": str(value)}

        updated = self.memory_service.update_single_preference(
            db=self.db,
            candidate_id=self.candidate_id,
            field=field,
            value=value,
            source="agent_tool",
        )
        return {
            "status": "success",
            "updated_field": field,
            "preferences": {
                "target_roles": updated.target_roles,
                "preferred_locations": updated.preferred_locations,
                "work_mode_preference": updated.work_mode_preference,
                "employment_types": updated.employment_types,
                "preferred_industries": updated.preferred_industries,
                "min_salary": updated.min_salary,
                "excluded_categories": updated.excluded_categories,
                "career_interests": updated.career_interests,
            },
        }

    # ---- Tool 5: recommend_jobs ----
    def recommend_jobs(self, args: dict[str, Any]) -> dict[str, Any]:
        validated = RecommendJobsArgs.model_validate(args)
        filters = JobSearchFilters(
            location=validated.location,
            work_mode=validated.work_mode,
            employment_type=validated.employment_type,
        )
        res = self.recommendation_service.recommend_for_candidate(
            db=self.db,
            candidate_id=self.candidate_id,
            query=validated.query,
            filters=filters,
            limit=validated.limit,
            include_llm_explanations=False,
        )
        items = []
        for rec in res.recommendations:
            item = AgentJobRecommendationItem(
                job_id=str(rec.job.id),
                title=rec.job.title,
                company=rec.job.company,
                location=rec.job.location,
                work_mode=rec.job.work_mode,
                employment_type=rec.job.employment_type,
                application_url=rec.job.application_url,
                salary_text=rec.job.salary_text or "Unavailable",
                match_score=rec.match_score,
                matching_skills=rec.matching_skills,
                missing_skills=rec.missing_required_skills,
                reason=rec.why_suitable,
                gap_summary=rec.potential_gaps,
                is_demo=rec.job.is_demo,
            )
            self.collected_recommendations[item.job_id] = item
            items.append(item.model_dump())

        return {
            "status": "success",
            "total_evaluated": res.total_evaluated,
            "recommendations": items,
        }

    # ---- Tool 6: save_job ----
    def save_job(self, args: dict[str, Any]) -> dict[str, Any]:
        validated = SaveJobArgs.model_validate(args)
        job = self._resolve_job(validated.job_id)
        if job is None:
            return {"status": "not_found", "error": f"Job '{validated.job_id}' not found."}

        existing = self.db.scalars(
            select(SavedJob).where(
                SavedJob.candidate_id == self.candidate_id,
                SavedJob.job_id == job.id,
            )
        ).first()
        if existing is not None:
            return {
                "status": "already_saved",
                "saved_job_id": str(existing.id),
                "job_id": str(job.id),
                "title": job.title,
                "company": job.company,
            }

        rec_item = self.collected_recommendations.get(str(job.id))
        saved = SavedJob(
            candidate_id=self.candidate_id,
            job_id=job.id,
            match_score=rec_item.match_score if rec_item else None,
            notes=sanitize_single_line(validated.notes, 500) if validated.notes else None,
        )
        self.db.add(saved)
        self.db.commit()
        self.db.refresh(saved)
        return {
            "status": "saved",
            "saved_job_id": str(saved.id),
            "job_id": str(job.id),
            "title": job.title,
            "company": job.company,
        }

    # ---- Tool 7: explain_match ----
    def explain_match(self, args: dict[str, Any]) -> dict[str, Any]:
        validated = ExplainMatchArgs.model_validate(args)
        job = self._resolve_job(validated.job_id)
        if job is None:
            return {"status": "not_found", "error": f"Job '{validated.job_id}' not found."}

        candidate = self.db.scalars(
            select(Candidate)
            .options(joinedload(Candidate.profile), joinedload(Candidate.preferences))
            .where(Candidate.id == self.candidate_id)
        ).first()
        if candidate is None:
            return {"status": "error", "error": "Candidate not found."}

        skills = collect_candidate_skills(candidate.profile)
        skills_lower = {s.lower() for s in skills}
        matching = [
            s for s in dict.fromkeys((job.required_skills or []) + (job.preferred_skills or []))
            if s.lower() in skills_lower
        ]
        missing = [s for s in (job.required_skills or []) if s.lower() not in skills_lower]
        pref_score, loc_note = compute_preference_compatibility(job, candidate.profile, candidate.preferences)
        rel_exp = extract_relevant_experience(job, candidate.profile)

        # Compute direct semantic similarity if embedding exists
        sem_score = 0.5
        if job.embedding_record and job.embedding_record.embedding:
            cand_vec = self.search_service.embedding_service.embed_text(
                " ".join(skills) or job.title
            )
            sem_score = self.search_service.embedding_service.cosine_similarity(
                cand_vec, job.embedding_record.embedding
            )

        rc = RetrievalCandidate(
            job=job,
            semantic_score=sem_score,
            keyword_score=0.5,
            skill_score=len(matching) / max(1, len(job.required_skills or [])),
            hybrid_score=0.5,
            matched_skills=matching,
            missing_skills=missing,
        )
        ranked = self.ranking_service.rank_candidates([rc], candidate, limit=1, include_llm_explanations=False)
        rec = ranked[0]
        why_suitable, potential_gaps = build_grounded_explanation(
            job=job,
            matching_skills=rec.matching_skills,
            missing_skills=rec.missing_required_skills,
            relevant_experience=rel_exp,
            location_summary=loc_note,
            breakdown=rec.score_breakdown,
        )

        return {
            "status": "success",
            "job_id": str(job.id),
            "title": job.title,
            "company": job.company,
            "match_score": rec.match_score,
            "matching_skills": rec.matching_skills,
            "missing_required_skills": rec.missing_required_skills,
            "relevant_experience": rel_exp,
            "location_compatibility": loc_note,
            "why_suitable": why_suitable,
            "potential_gaps": potential_gaps,
        }

    def execute(self, tool_name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
        """Dispatch a tool call safely with validation and execution logging."""
        handlers = {
            "parse_resume": self.parse_resume,
            "search_jobs": self.search_jobs,
            "get_job_details": self.get_job_details,
            "update_preferences": self.update_preferences,
            "recommend_jobs": self.recommend_jobs,
            "save_job": self.save_job,
            "explain_match": self.explain_match,
        }
        args = arguments or {}
        if tool_name not in handlers:
            result = {"status": "error", "error": f"Unknown tool '{tool_name}'."}
            self.execution_records.append(
                ToolExecutionRecord(
                    tool_name=tool_name,
                    arguments=args,
                    status="error",
                    summary=result["error"],
                )
            )
            return result

        try:
            result = handlers[tool_name](args)
            status = str(result.get("status", "success"))
            summary = self._summarize_result(tool_name, result)
            self.execution_records.append(
                ToolExecutionRecord(
                    tool_name=tool_name,
                    arguments=args,
                    status=status,
                    summary=summary,
                )
            )
            logger.info("Executed tool=%s status=%s summary=%s", tool_name, status, summary)
            return result
        except ValidationError as exc:
            err_msg = f"Invalid arguments for {tool_name}: {exc.errors()}"
            self.execution_records.append(
                ToolExecutionRecord(
                    tool_name=tool_name,
                    arguments=args,
                    status="validation_error",
                    summary=err_msg[:300],
                )
            )
            return {"status": "validation_error", "error": err_msg}
        except Exception as exc:
            logger.exception("Tool %s failed unexpectedly", tool_name)
            err_msg = f"Tool execution error: {exc}"
            self.execution_records.append(
                ToolExecutionRecord(
                    tool_name=tool_name,
                    arguments=args,
                    status="error",
                    summary=err_msg[:300],
                )
            )
            return {"status": "error", "error": err_msg}

    @staticmethod
    def _summarize_result(tool_name: str, result: dict[str, Any]) -> str:
        if tool_name in {"search_jobs", "recommend_jobs"}:
            count = len(result.get("jobs") or result.get("recommendations") or [])
            return f"Returned {count} job(s)"
        if tool_name == "update_preferences":
            return f"Updated {result.get('updated_field', 'preference')}"
        if tool_name == "save_job":
            return f"{result.get('status')}: {result.get('title', '')}"
        if tool_name == "get_job_details":
            job = result.get("job") or {}
            return f"Loaded details for {job.get('title', 'unknown')}"
        if tool_name == "explain_match":
            return f"Score {result.get('match_score', 'N/A')}/100 for {result.get('title', '')}"
        return str(result.get("status", "done"))


def build_gemini_tools():
    """Return official google.genai Tool declarations for all 7 backend tools."""
    from google.genai import types

    declarations = [
        types.FunctionDeclaration(
            name="parse_resume",
            description="Extract structured candidate skills, education, projects, and experience from resume text.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "resume_text": {"type": "string", "description": "Raw text extracted from a candidate resume."}
                },
                "required": ["resume_text"],
            },
        ),
        types.FunctionDeclaration(
            name="search_jobs",
            description="Search the job database using hybrid semantic vector search + keyword search + filters.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Natural-language search query."},
                    "location": {"type": "string", "description": "City or region filter, e.g. Bangalore or Remote."},
                    "work_mode": {"type": "string", "enum": ["remote", "hybrid", "on-site"]},
                    "employment_type": {"type": "string", "enum": ["internship", "full-time", "part-time", "contract"]},
                    "experience_level": {"type": "string", "description": "e.g. intern, entry, junior, mid"},
                    "required_skills": {"type": "array", "items": {"type": "string"}},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                },
                "required": ["query"],
            },
        ),
        types.FunctionDeclaration(
            name="get_job_details",
            description="Retrieve complete stored details for a specific job ID.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "UUID or external_id of the job."}
                },
                "required": ["job_id"],
            },
        ),
        types.FunctionDeclaration(
            name="update_preferences",
            description=(
                "Persistently update one candidate preference field in PostgreSQL so it is remembered across sessions."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "preference_field": {
                        "type": "string",
                        "enum": sorted(ALLOWED_PREFERENCE_FIELDS),
                    },
                    "new_value": {
                        "description": (
                            "New value: list of strings for array fields (target_roles, preferred_locations, "
                            "employment_types, preferred_industries, excluded_categories, career_interests), "
                            "or string for work_mode_preference (remote/hybrid/on-site/any), or integer for min_salary."
                        )
                    },
                },
                "required": ["preference_field", "new_value"],
            },
        ),
        types.FunctionDeclaration(
            name="recommend_jobs",
            description="Retrieve and rank personalized job recommendations for the candidate using their profile and saved preferences.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Optional extra focus query."},
                    "location": {"type": "string"},
                    "work_mode": {"type": "string", "enum": ["remote", "hybrid", "on-site"]},
                    "employment_type": {"type": "string", "enum": ["internship", "full-time", "part-time", "contract"]},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 15},
                },
            },
        ),
        types.FunctionDeclaration(
            name="save_job",
            description="Save a job to the candidate's persistent shortlist.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "UUID or external_id of the job to save."},
                    "notes": {"type": "string", "description": "Optional note from the candidate."},
                },
                "required": ["job_id"],
            },
        ),
        types.FunctionDeclaration(
            name="explain_match",
            description="Generate an evidence-based breakdown of matching skills, gaps, and fit for a specific job.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "UUID or external_id of the job."}
                },
                "required": ["job_id"],
            },
        ),
    ]
    return [types.Tool(function_declarations=declarations)]
