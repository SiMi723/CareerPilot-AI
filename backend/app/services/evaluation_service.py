"""Offline retrieval and explanation evaluation module."""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.evaluation import EvaluationJudgment, EvaluationQuery
from app.models.job import Job
from app.schemas.evaluation import (
    EvaluationReport,
    ExplanationEvalSummary,
    MethodMetrics,
    QueryEvalDetail,
)
from app.services.ranking_service import build_grounded_explanation, compute_preference_compatibility
from app.services.semantic_search import SemanticSearchService
from app.schemas.recommendation import ScoreBreakdown

logger = logging.getLogger(__name__)


def precision_at_k(retrieved_ids: Sequence[str], relevant_ids: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top_k = list(retrieved_ids)[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for item in top_k if item in relevant_ids)
    return hits / k


def recall_at_k(retrieved_ids: Sequence[str], relevant_ids: set[str], k: int) -> float:
    if not relevant_ids:
        return 0.0
    top_k = list(retrieved_ids)[:k]
    hits = sum(1 for item in top_k if item in relevant_ids)
    return hits / len(relevant_ids)


def dcg_at_k(retrieved_ids: Sequence[str], relevance_map: dict[str, int], k: int) -> float:
    dcg = 0.0
    for rank, item_id in enumerate(list(retrieved_ids)[:k], start=1):
        rel = max(0, relevance_map.get(item_id, 0))
        if rel > 0:
            dcg += (2**rel - 1) / math.log2(rank + 1)
    return dcg


def ndcg_at_k(retrieved_ids: Sequence[str], relevance_map: dict[str, int], k: int) -> float:
    ideal_grades = sorted((g for g in relevance_map.values() if g > 0), reverse=True)[:k]
    if not ideal_grades:
        return 0.0
    idcg = sum((2**rel - 1) / math.log2(rank + 1) for rank, rel in enumerate(ideal_grades, start=1))
    if idcg <= 0:
        return 0.0
    return dcg_at_k(retrieved_ids, relevance_map, k) / idcg


def reciprocal_rank(retrieved_ids: Sequence[str], relevant_ids: set[str]) -> float:
    for rank, item_id in enumerate(retrieved_ids, start=1):
        if item_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def evaluate_explanation_deterministic(
    job: Job,
    candidate_skills: list[str],
    why_suitable: str,
    potential_gaps: str,
    matching_skills: list[str],
    missing_skills: list[str],
) -> dict[str, Any]:
    """Deterministic checks for explanation groundedness, correctness, completeness, and unsupported claims."""
    job_vocab = {s.lower() for s in (job.required_skills or []) + (job.preferred_skills or [])}
    cand_vocab = {s.lower() for s in candidate_skills}

    # Correctness: claimed matching skills must exist in both candidate skills & job skills
    matching_valid = all(
        s.lower() in job_vocab and s.lower() in cand_vocab for s in matching_skills
    )
    # Missing skills must actually be required by job and absent from candidate skills
    req_vocab = {s.lower() for s in (job.required_skills or [])}
    missing_valid = all(
        s.lower() in req_vocab and s.lower() not in cand_vocab for s in missing_skills
    )

    text_blob = f"{why_suitable} {potential_gaps}".lower()
    grounded_company_or_role = (
        job.title.lower() in text_blob
        or job.category.lower() in text_blob
        or job.location.lower() in text_blob
        or any(s.lower() in text_blob for s in matching_skills[:3])
    )
    # Check that no fabricated salary or fake external URL appears
    has_unsupported_claim = ("$" in text_blob and not job.salary_text) or (
        "http" in text_blob and job.application_url.lower() not in text_blob
    )
    completeness = bool(why_suitable.strip()) and bool(potential_gaps.strip())

    return {
        "job_external_id": job.external_id,
        "grounded": grounded_company_or_role and not has_unsupported_claim,
        "correct": matching_valid and missing_valid,
        "complete": completeness,
        "unsupported_claim": has_unsupported_claim,
    }


class EvaluationService:
    """Runs benchmark retrieval & explanation evaluations and persists results."""

    def __init__(self, search_service: SemanticSearchService | None = None) -> None:
        self.search_service = search_service or SemanticSearchService()

    def seed_benchmark_from_file(self, db: Session, benchmark_path: Path) -> int:
        if not benchmark_path.exists():
            return 0
        payload = json.loads(benchmark_path.read_text(encoding="utf-8"))
        queries = payload.get("queries", [])
        jobs_by_ext = {j.external_id: j for j in db.scalars(select(Job)).all()}
        synced = 0

        for entry in queries:
            qkey = entry["query_key"]
            eq = db.scalars(
                select(EvaluationQuery).where(EvaluationQuery.query_key == qkey)
            ).first()
            if eq is None:
                eq = EvaluationQuery(
                    query_key=qkey,
                    query_text=entry["query_text"],
                    category=entry["category"],
                    candidate_context=entry.get("candidate_context", {}),
                )
                db.add(eq)
                db.flush()
            else:
                eq.query_text = entry["query_text"]
                eq.category = entry["category"]
                eq.candidate_context = entry.get("candidate_context", {})

            existing_judgments = {
                j.job_id: j
                for j in db.scalars(
                    select(EvaluationJudgment).where(EvaluationJudgment.query_id == eq.id)
                ).all()
            }
            for item in entry.get("judgments", []):
                job = jobs_by_ext.get(item["external_id"])
                if job is None:
                    continue
                grade = int(item["relevance_grade"])
                if job.id in existing_judgments:
                    existing_judgments[job.id].relevance_grade = grade
                    existing_judgments[job.id].notes = item.get("notes")
                else:
                    db.add(
                        EvaluationJudgment(
                            query_id=eq.id,
                            job_id=job.id,
                            relevance_grade=grade,
                            notes=item.get("notes"),
                        )
                    )
            synced += 1
        db.commit()
        return synced

    def run_evaluation(
        self,
        db: Session,
        benchmark_path: Path | None = None,
        save_reports: bool = True,
    ) -> EvaluationReport:
        settings = get_settings()
        b_path = benchmark_path or (settings.DATA_DIR / "evaluation_queries.json")
        if b_path.exists():
            self.seed_benchmark_from_file(db, b_path)

        queries = list(db.scalars(select(EvaluationQuery)).all())
        total_jobs = len(db.scalars(select(Job.id)).all())

        methods = ["keyword", "semantic", "hybrid"]
        agg: dict[str, dict[str, list[float]]] = {
            m: {"p5": [], "p10": [], "r5": [], "r10": [], "ndcg5": [], "ndcg10": [], "mrr": []}
            for m in methods
        }
        query_details: list[QueryEvalDetail] = []
        exp_checks: list[dict[str, Any]] = []

        for eq in queries:
            judgments = list(
                db.scalars(
                    select(EvaluationJudgment).where(EvaluationJudgment.query_id == eq.id)
                ).all()
            )
            rel_map = {str(j.job_id): j.relevance_grade for j in judgments if j.relevance_grade > 0}
            rel_set = set(rel_map.keys())
            if not rel_set:
                continue

            cand_ctx = eq.candidate_context or {}
            cand_skills = list(cand_ctx.get("skills", []))

            per_method_scores: dict[str, dict[str, float]] = {}
            top5_by_method: dict[str, list[str]] = {}

            for method in methods:
                results = self.search_service.retrieve(
                    db=db,
                    query=eq.query_text,
                    candidate_skills=cand_skills,
                    mode=method,
                    top_k=20,
                )
                retrieved_ids = [str(r.job.id) for r in results]
                top5_by_method[method] = [r.job.external_id for r in results[:5]]

                p5 = precision_at_k(retrieved_ids, rel_set, 5)
                p10 = precision_at_k(retrieved_ids, rel_set, 10)
                r5 = recall_at_k(retrieved_ids, rel_set, 5)
                r10 = recall_at_k(retrieved_ids, rel_set, 10)
                n5 = ndcg_at_k(retrieved_ids, rel_map, 5)
                n10 = ndcg_at_k(retrieved_ids, rel_map, 10)
                mrr_val = reciprocal_rank(retrieved_ids, rel_set)

                agg[method]["p5"].append(p5)
                agg[method]["p10"].append(p10)
                agg[method]["r5"].append(r5)
                agg[method]["r10"].append(r10)
                agg[method]["ndcg5"].append(n5)
                agg[method]["ndcg10"].append(n10)
                agg[method]["mrr"].append(mrr_val)

                per_method_scores[method] = {
                    "precision_at_5": round(p5, 4),
                    "precision_at_10": round(p10, 4),
                    "recall_at_5": round(r5, 4),
                    "recall_at_10": round(r10, 4),
                    "ndcg_at_5": round(n5, 4),
                    "ndcg_at_10": round(n10, 4),
                    "mrr": round(mrr_val, 4),
                }

                # Evaluate explanation quality on top-2 hybrid hits
                if method == "hybrid":
                    cand_skills_l = {s.lower() for s in cand_skills}
                    for r in results[:2]:
                        matching = [
                            s for s in dict.fromkeys((r.job.required_skills or []) + (r.job.preferred_skills or []))
                            if s.lower() in cand_skills_l
                        ]
                        missing = [
                            s for s in (r.job.required_skills or [])
                            if s.lower() not in cand_skills_l
                        ]
                        _, loc_note = compute_preference_compatibility(r.job, None, None)
                        bd = ScoreBreakdown(
                            semantic_similarity=r.semantic_score,
                            skill_overlap=r.skill_score,
                            keyword_relevance=r.keyword_score,
                            preference_compatibility=0.8,
                            weights_used=settings.ranking_weights,
                        )
                        why, gaps = build_grounded_explanation(
                            job=r.job,
                            matching_skills=matching,
                            missing_skills=missing,
                            relevant_experience=[],
                            location_summary=loc_note,
                            breakdown=bd,
                        )
                        exp_checks.append(
                            evaluate_explanation_deterministic(
                                job=r.job,
                                candidate_skills=cand_skills,
                                why_suitable=why,
                                potential_gaps=gaps,
                                matching_skills=matching,
                                missing_skills=missing,
                            )
                        )

            query_details.append(
                QueryEvalDetail(
                    query_key=eq.query_key,
                    query_text=eq.query_text,
                    category=eq.category,
                    relevant_count=len(rel_set),
                    keyword_top5_ids=top5_by_method["keyword"],
                    semantic_top5_ids=top5_by_method["semantic"],
                    hybrid_top5_ids=top5_by_method["hybrid"],
                    per_method=per_method_scores,
                )
            )

        def _avg(vals: list[float]) -> float:
            return round(sum(vals) / len(vals), 4) if vals else 0.0

        comparison = [
            MethodMetrics(
                method=m,
                precision_at_5=_avg(agg[m]["p5"]),
                precision_at_10=_avg(agg[m]["p10"]),
                recall_at_5=_avg(agg[m]["r5"]),
                recall_at_10=_avg(agg[m]["r10"]),
                ndcg_at_5=_avg(agg[m]["ndcg5"]),
                ndcg_at_10=_avg(agg[m]["ndcg10"]),
                mrr=_avg(agg[m]["mrr"]),
            )
            for m in methods
        ]

        total_exp = len(exp_checks)
        exp_summary = ExplanationEvalSummary(
            total_evaluated=total_exp,
            groundedness_rate=round(
                sum(1 for e in exp_checks if e["grounded"]) / max(1, total_exp), 4
            ),
            correctness_rate=round(
                sum(1 for e in exp_checks if e["correct"]) / max(1, total_exp), 4
            ),
            completeness_rate=round(
                sum(1 for e in exp_checks if e["complete"]) / max(1, total_exp), 4
            ),
            unsupported_claim_rate=round(
                sum(1 for e in exp_checks if e["unsupported_claim"]) / max(1, total_exp), 4
            ),
            details=exp_checks[:20],
        )

        report = EvaluationReport(
            generated_at=datetime.now(timezone.utc),
            is_benchmark_data=True,
            dataset_size_jobs=total_jobs,
            dataset_size_queries=len(query_details),
            embedding_model=(
                f"{self.search_service.embedding_service.model_name}"
                + (" (fallback)" if self.search_service.embedding_service.is_fallback else "")
            ),
            retrieval_comparison=comparison,
            explanation_evaluation=exp_summary,
            query_results=query_details,
            notes=(
                "Offline benchmark evaluated on labelled demo queries and demo jobs. "
                "Metrics are computed deterministically from actual retrieval outputs."
            ),
        )

        if save_reports:
            self._write_report_files(report, settings.EVALUATION_DIR / "reports")

        return report

    def _write_report_files(self, report: EvaluationReport, reports_dir: Path) -> None:
        reports_dir.mkdir(parents=True, exist_ok=True)
        json_path = reports_dir / "latest_evaluation.json"
        md_path = reports_dir / "latest_evaluation.md"

        json_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

        lines = [
            "# CareerPilot AI — Retrieval & Explanation Evaluation Report",
            "",
            f"- **Generated at:** {report.generated_at.isoformat()}",
            f"- **Dataset:** {report.dataset_size_jobs} demo jobs, {report.dataset_size_queries} labelled benchmark queries",
            f"- **Embedding Model:** `{report.embedding_model}`",
            "",
            "## Retrieval Comparison",
            "",
            "| Method | P@5 | P@10 | R@5 | R@10 | NDCG@5 | NDCG@10 | MRR |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for m in report.retrieval_comparison:
            lines.append(
                f"| {m.method} | {m.precision_at_5:.4f} | {m.precision_at_10:.4f} | "
                f"{m.recall_at_5:.4f} | {m.recall_at_10:.4f} | {m.ndcg_at_5:.4f} | "
                f"{m.ndcg_at_10:.4f} | {m.mrr:.4f} |"
            )

        exp = report.explanation_evaluation
        lines.extend(
            [
                "",
                "## Explanation Quality (Deterministic Grounding Checks)",
                "",
                f"- **Explanations Evaluated:** {exp.total_evaluated}",
                f"- **Groundedness Rate:** {exp.groundedness_rate:.2%}",
                f"- **Correctness Rate:** {exp.correctness_rate:.2%}",
                f"- **Completeness Rate:** {exp.completeness_rate:.2%}",
                f"- **Unsupported Claim Rate:** {exp.unsupported_claim_rate:.2%}",
                "",
                f"> {report.notes}",
            ]
        )
        md_path.write_text("\n".join(lines), encoding="utf-8")

    def get_latest_report(self, db: Session) -> EvaluationReport:
        settings = get_settings()
        json_path = settings.EVALUATION_DIR / "reports" / "latest_evaluation.json"
        if json_path.exists():
            try:
                return EvaluationReport.model_validate_json(json_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return self.run_evaluation(db=db, save_reports=True)
