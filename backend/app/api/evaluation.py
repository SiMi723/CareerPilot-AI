"""Evaluation metrics and benchmark execution API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.db.session import get_db
from app.schemas.evaluation import EvaluationReport
from app.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/api/v1/evaluation", tags=["Evaluation"])


@router.get("/metrics", response_model=EvaluationReport)
def get_evaluation_metrics(db: Session = Depends(get_db)) -> EvaluationReport:
    return EvaluationService().get_latest_report(db)


@router.post("/run", response_model=EvaluationReport)
@limiter.limit("10/minute")
def run_evaluation(request: Request, db: Session = Depends(get_db)) -> EvaluationReport:
    return EvaluationService().run_evaluation(db=db, save_reports=True)
