"""Personalized job ranking and grounded explanation service."""

from __future__ import annotations

import logging
from typing import Any

from app.core.config import get_settings
from app.models.candidate import Candidate, CandidatePreference, CandidateProfile
from app.models.job import Job
from app.schemas.job import JobOut
from app.schemas.recommendation import RecommendedJobOut, ScoreBreakdown
from app.services.semantic_search import RetrievalCandidate

logger = logging.getLogger(__name__)


def collect_candidate_skills(profile: CandidateProfile | None) -> list[str]:
    """Gather deduplicated candidate skills across all profile skill sections."""
    if not profile:
        return []
    combined = (
        list(profile.technical_skills or [])
        + list(profile.programming_languages or [])
        + list(profile.frameworks_technologies or [])
    )
    seen: set[str] = set()
    result: list[str] = []
    for item in combined:
        cleaned = item.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


def compute_preference_compatibility(
    job: Job,
    profile: CandidateProfile | None,
    preferences: CandidatePreference | None,
) -> tuple[float, str]:
    """Compute normalized [0, 1] compatibility with role, location, work mode, employment type, and salary."""
    checks: list[float] = []
    location_notes: list[str] = []

    # 1. Work mode compatibility
    pref_mode = (preferences.work_mode_preference if preferences else None) or "any"
    pref_mode_l = pref_mode.lower()
    job_mode_l = (job.work_mode or "hybrid").lower()
    if pref_mode_l == "any":
        checks.append(0.85)
    elif pref_mode_l == job_mode_l:
        checks.append(1.0)
        location_notes.append(f"Matches preferred {job.work_mode} work mode")
    elif job_mode_l == "remote":
        checks.append(0.9)
        location_notes.append("Remote role offers high location flexibility")
    elif pref_mode_l == "remote" and job_mode_l == "hybrid":
        checks.append(0.45)
        location_notes.append(f"Hybrid in {job.location} (you prefer remote)")
    else:
        checks.append(0.3)
        location_notes.append(f"{job.work_mode.title()} in {job.location} (prefers {pref_mode})")

    # 2. Location compatibility
    pref_locs = [
        loc.strip().lower()
        for loc in ((preferences.preferred_locations or []) if preferences else [])
        if loc.strip()
    ]
    job_loc_l = (job.location or "").lower()
    if not pref_locs:
        checks.append(0.8)
    elif job_mode_l == "remote" or "remote" in job_loc_l:
        checks.append(1.0)
        location_notes.append("Remote-friendly")
    elif any(pl in job_loc_l or job_loc_l in pl for pl in pref_locs):
        checks.append(1.0)
        location_notes.append(f"Located in preferred city ({job.location})")
    else:
        checks.append(0.25)
        location_notes.append(f"Located in {job.location}, outside preferred locations")

    # 3. Employment type compatibility
    pref_emp = [
        e.strip().lower()
        for e in ((preferences.employment_types or []) if preferences else [])
        if e.strip()
    ]
    if not pref_emp:
        checks.append(0.8)
    elif job.employment_type.lower() in pref_emp:
        checks.append(1.0)
    else:
        checks.append(0.35)

    # 4. Target roles / category alignment
    target_roles = (
        list((preferences.target_roles or []) if preferences else [])
        + list((profile.target_roles or []) if profile else [])
    )
    if not target_roles:
        checks.append(0.75)
    else:
        title_cat = f"{job.title} {job.category}".lower()
        if any(role.lower() in title_cat or any(w in title_cat for w in role.lower().split() if len(w) > 2) for role in target_roles):
            checks.append(1.0)
        else:
            checks.append(0.4)

    # 5. Salary compatibility (do NOT reject if job salary is missing!)
    if preferences and preferences.min_salary and job.salary_max:
        if job.salary_max >= preferences.min_salary:
            checks.append(1.0)
        else:
            checks.append(0.3)

    score = sum(checks) / max(1, len(checks))
    summary = "; ".join(dict.fromkeys(location_notes)) if location_notes else f"{job.location} ({job.work_mode})"
    return round(min(1.0, max(0.0, score)), 4), summary


def extract_relevant_experience(job: Job, profile: CandidateProfile | None) -> list[str]:
    """Identify candidate projects, internships, research, or work overlapping with the job."""
    if not profile:
        return []
    job_terms = {s.lower() for s in (job.required_skills or []) + (job.preferred_skills or [])}
    job_terms.update(w.lower() for w in job.title.split() if len(w) > 3)

    relevant: list[str] = []
    buckets = [
        ("Internship", profile.internship_experience or []),
        ("Work", profile.work_experience or []),
        ("Research", profile.research_experience or []),
        ("Project", profile.projects or []),
    ]
    for label, entries in buckets:
        for item in entries:
            if not isinstance(item, dict):
                continue
            title = item.get("title") or item.get("name") or ""
            desc = item.get("description") or ""
            techs = item.get("technologies") or item.get("skills") or []
            blob = f"{title} {desc} {' '.join(str(t) for t in techs)}".lower()
            if any(term in blob for term in job_terms) and title:
                relevant.append(f"{label}: {title}")
    return relevant[:4]


def passes_dealbreakers(
    job: Job,
    preferences: CandidatePreference | None,
) -> bool:
    """Apply explicit candidate deal-breakers without rejecting missing optional fields."""
    if not preferences:
        return True
    for excluded in preferences.excluded_categories or []:
        if excluded and excluded.strip().lower() in (job.category or "").lower():
            return False
    return True


def build_grounded_explanation(
    job: Job,
    matching_skills: list[str],
    missing_skills: list[str],
    relevant_experience: list[str],
    location_summary: str,
    breakdown: ScoreBreakdown,
) -> tuple[str, str]:
    """Construct strictly grounded suitability and gap explanations from observed fields."""
    reasons: list[str] = []
    if matching_skills:
        reasons.append(
            f"Matches {len(matching_skills)} key skill(s): {', '.join(matching_skills[:6])}."
        )
    else:
        reasons.append(f"Aligns with {job.category} role focus ({job.title}).")

    if relevant_experience:
        reasons.append(f"Relevant background: {'; '.join(relevant_experience[:2])}.")

    reasons.append(
        f"Location/mode fit: {location_summary} "
        f"(semantic similarity {round(breakdown.semantic_similarity * 100)}%, "
        f"skill overlap {round(breakdown.skill_overlap * 100)}%)."
    )
    why_suitable = " ".join(reasons)

    if missing_skills:
        potential_gaps = (
            f"Listed required skills not yet found in profile: {', '.join(missing_skills[:6])}."
        )
    else:
        potential_gaps = "No critical required skill gaps detected against listed requirements."

    return why_suitable, potential_gaps


class RankingService:
    """Scores and ranks retrieved jobs with configurable weighted scoring."""

    def rank_candidates(
        self,
        candidates: list[RetrievalCandidate],
        candidate: Candidate | None,
        limit: int = 10,
        include_llm_explanations: bool = False,
    ) -> list[RecommendedJobOut]:
        settings = get_settings()
        weights = settings.ranking_weights
        profile = candidate.profile if candidate else None
        preferences = candidate.preferences if candidate else None
        cand_skills = collect_candidate_skills(profile)
        cand_skills_lower = {s.lower() for s in cand_skills}

        ranked: list[RecommendedJobOut] = []
        for item in candidates:
            job = item.job
            if not passes_dealbreakers(job, preferences):
                continue

            # Recompute skill overlap cleanly against full candidate profile + query
            req_skills = list(job.required_skills or [])
            pref_skills = list(job.preferred_skills or [])
            matching = [
                s for s in dict.fromkeys(req_skills + pref_skills)
                if s.lower() in cand_skills_lower or s in item.matched_skills
            ]
            missing_req = [
                s for s in req_skills
                if s.lower() not in cand_skills_lower and s not in item.matched_skills
            ]

            if req_skills:
                req_match_count = len(req_skills) - len(missing_req)
                pref_match_count = len([s for s in pref_skills if s in matching])
                skill_score = min(
                    1.0,
                    0.82 * (req_match_count / len(req_skills))
                    + 0.18 * (pref_match_count / max(1, len(pref_skills))),
                )
            else:
                skill_score = item.skill_score

            pref_score, location_summary = compute_preference_compatibility(job, profile, preferences)

            breakdown = ScoreBreakdown(
                semantic_similarity=round(item.semantic_score, 4),
                skill_overlap=round(skill_score, 4),
                keyword_relevance=round(item.keyword_score, 4),
                preference_compatibility=round(pref_score, 4),
                weights_used=weights,
            )

            weighted_sum = (
                weights["semantic"] * breakdown.semantic_similarity
                + weights["skill"] * breakdown.skill_overlap
                + weights["keyword"] * breakdown.keyword_relevance
                + weights["preference"] * breakdown.preference_compatibility
            )
            match_score = round(min(100.0, max(0.0, weighted_sum * 100.0)), 1)

            relevant_exp = extract_relevant_experience(job, profile)
            why_suitable, potential_gaps = build_grounded_explanation(
                job=job,
                matching_skills=matching,
                missing_skills=missing_req,
                relevant_experience=relevant_exp,
                location_summary=location_summary,
                breakdown=breakdown,
            )

            ranked.append(
                RecommendedJobOut(
                    job=JobOut.model_validate(job),
                    match_score=match_score,
                    score_breakdown=breakdown,
                    matching_skills=matching,
                    missing_required_skills=missing_req,
                    relevant_experience=relevant_exp,
                    location_compatibility=location_summary,
                    why_suitable=why_suitable,
                    potential_gaps=potential_gaps,
                    explanation_source="grounded_deterministic",
                )
            )

        ranked.sort(key=lambda r: r.match_score, reverse=True)
        top_ranked = ranked[:limit]

        if include_llm_explanations and settings.has_gemini_key and top_ranked:
            self._enrich_top_explanations_with_gemini(top_ranked[:5], profile, preferences)

        return top_ranked

    def _enrich_top_explanations_with_gemini(
        self,
        items: list[RecommendedJobOut],
        profile: CandidateProfile | None,
        preferences: CandidatePreference | None,
    ) -> None:
        """Optionally polish explanation prose with Gemini while staying strictly grounded."""
        try:
            from google import genai
            from google.genai import types
            from pydantic import BaseModel

            class PolishedExplanation(BaseModel):
                job_id: str
                why_suitable: str
                potential_gaps: str

            class ExplanationBatch(BaseModel):
                explanations: list[PolishedExplanation]

            settings = get_settings()
            client = genai.Client(
                api_key=settings.GEMINI_API_KEY,
                http_options=types.HttpOptions(timeout=settings.LLM_TIMEOUT_SECONDS * 1000),
            )

            facts: list[dict[str, Any]] = []
            for rec in items:
                facts.append(
                    {
                        "job_id": str(rec.job.id),
                        "title": rec.job.title,
                        "company": rec.job.company,
                        "location": rec.job.location,
                        "work_mode": rec.job.work_mode,
                        "match_score": rec.match_score,
                        "matching_skills": rec.matching_skills,
                        "missing_required_skills": rec.missing_required_skills,
                        "relevant_experience": rec.relevant_experience,
                        "location_compatibility": rec.location_compatibility,
                    }
                )

            prompt = (
                "Write concise, evidence-based 1-2 sentence suitability and skill-gap explanations "
                "for each job below. STRICT RULE: Only reference skills, experience, location, and "
                "metrics provided in the JSON payload. Never invent requirements, salaries, or URLs.\n\n"
                f"Candidate experience_level={profile.experience_level if profile else 'unknown'}, "
                f"target_roles={preferences.target_roles if preferences else []}\n"
                f"Jobs JSON: {facts}"
            )

            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=ExplanationBatch,
                ),
            )
            batch = (
                response.parsed
                if isinstance(response.parsed, ExplanationBatch)
                else ExplanationBatch.model_validate_json(response.text)
            )
            by_id = {e.job_id: e for e in batch.explanations}
            for rec in items:
                polished = by_id.get(str(rec.job.id))
                if polished:
                    rec.why_suitable = polished.why_suitable
                    rec.potential_gaps = polished.potential_gaps
                    rec.explanation_source = "gemini_grounded"
        except Exception as exc:
            logger.warning("Gemini explanation polishing skipped (%s); keeping deterministic grounded text.", exc)
