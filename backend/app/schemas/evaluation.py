"""Pydantic v2 schemas for retrieval and explanation evaluation."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MethodMetrics(BaseModel):
    method: str
    precision_at_5: float = Field(ge=0.0, le=1.0)
    precision_at_10: float = Field(ge=0.0, le=1.0)
    recall_at_5: float = Field(ge=0.0, le=1.0)
    recall_at_10: float = Field(ge=0.0, le=1.0)
    ndcg_at_5: float = Field(ge=0.0, le=1.0)
    ndcg_at_10: float = Field(ge=0.0, le=1.0)
    mrr: float = Field(ge=0.0, le=1.0)


class ExplanationEvalSummary(BaseModel):
    total_evaluated: int
    groundedness_rate: float = Field(ge=0.0, le=1.0)
    correctness_rate: float = Field(ge=0.0, le=1.0)
    completeness_rate: float = Field(ge=0.0, le=1.0)
    unsupported_claim_rate: float = Field(ge=0.0, le=1.0)
    details: list[dict[str, Any]] = Field(default_factory=list)


class QueryEvalDetail(BaseModel):
    query_key: str
    query_text: str
    category: str
    relevant_count: int
    keyword_top5_ids: list[str]
    semantic_top5_ids: list[str]
    hybrid_top5_ids: list[str]
    per_method: dict[str, dict[str, float]]


class EvaluationReport(BaseModel):
    generated_at: datetime
    is_benchmark_data: bool = True
    dataset_size_jobs: int
    dataset_size_queries: int
    embedding_model: str
    retrieval_comparison: list[MethodMetrics]
    explanation_evaluation: ExplanationEvalSummary
    query_results: list[QueryEvalDetail]
    notes: str
