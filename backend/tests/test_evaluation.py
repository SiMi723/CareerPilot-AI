"""Tests for retrieval evaluation metrics (Precision, Recall, NDCG, MRR) and report generation."""

from __future__ import annotations

from pathlib import Path

from app.services.evaluation_service import (
    EvaluationService,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from app.services.job_ingestion import JobIngestionService
from app.services.semantic_search import SemanticSearchService


def test_ir_metric_math():
    retrieved = ["j1", "j2", "j3", "j4", "j5"]
    rel_map = {"j1": 3, "j3": 2, "j6": 1}
    rel_set = set(rel_map.keys())

    assert precision_at_k(retrieved, rel_set, 5) == 2 / 5
    assert abs(recall_at_k(retrieved, rel_set, 5) - (2 / 3)) < 1e-6
    assert reciprocal_rank(["j2", "j3", "j1"], rel_set) == 0.5

    perfect = ndcg_at_k(["j1", "j3", "j6"], rel_map, 5)
    assert abs(perfect - 1.0) < 1e-6

    suboptimal = ndcg_at_k(["j2", "j3", "j1"], rel_map, 5)
    assert 0.0 < suboptimal < 1.0


def test_end_to_end_evaluation_pipeline(db_session, fast_embedder):
    root = Path(__file__).resolve().parents[2]
    demo_csv = root / "data" / "demo_jobs.csv"
    eval_json = root / "data" / "evaluation_queries.json"

    JobIngestionService(embedding_service=fast_embedder).ingest_csv_file(db_session, demo_csv)
    svc = EvaluationService(search_service=SemanticSearchService(embedding_service=fast_embedder))
    report = svc.run_evaluation(db=db_session, benchmark_path=eval_json, save_reports=False)

    assert report.dataset_size_jobs >= 100
    assert report.dataset_size_queries == 9
    assert len(report.retrieval_comparison) == 3

    for method_row in report.retrieval_comparison:
        assert 0.0 <= method_row.precision_at_5 <= 1.0
        assert 0.0 <= method_row.recall_at_10 <= 1.0
        assert 0.0 <= method_row.ndcg_at_5 <= 1.0
        assert 0.0 <= method_row.mrr <= 1.0

    assert report.explanation_evaluation.total_evaluated > 0
    assert report.explanation_evaluation.groundedness_rate == 1.0
    assert report.explanation_evaluation.unsupported_claim_rate == 0.0
