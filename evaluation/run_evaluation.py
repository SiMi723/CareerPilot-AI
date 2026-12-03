"""Execute offline retrieval & explanation evaluation and generate JSON + Markdown reports."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core.config import configure_logging, get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.services.evaluation_service import EvaluationService  # noqa: E402
from app.services.job_ingestion import JobIngestionService  # noqa: E402

configure_logging()


def main() -> None:
    settings = get_settings()
    db_url = os.environ.get("EVAL_DATABASE_URL") or settings.DATABASE_URL

    # Try configured DB first; fall back to ephemeral SQLite if Postgres is not running locally
    engine = None
    try:
        test_engine = create_engine(db_url, future=True)
        with test_engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        engine = test_engine
    except Exception as exc:
        print(f"[INFO] Configured DB unreachable ({exc}); running standalone evaluation with ephemeral SQLite DB.")
        engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(bind=engine)

    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    with Session() as db:
        has_jobs = db.scalars(select(Job.id).limit(1)).first() is not None
        if not has_jobs:
            demo_csv = settings.DATA_DIR / "demo_jobs.csv"
            ingest_res = JobIngestionService().ingest_csv_file(db, demo_csv)
            print(f"[INFO] Ingested {ingest_res.inserted} demo jobs for evaluation.")

        report = EvaluationService().run_evaluation(
            db=db,
            benchmark_path=settings.DATA_DIR / "evaluation_queries.json",
            save_reports=True,
        )

    print("\n=== CareerPilot AI Evaluation Results ===")
    print(f"Jobs: {report.dataset_size_jobs} | Queries: {report.dataset_size_queries} | Model: {report.embedding_model}")
    for m in report.retrieval_comparison:
        print(
            f"  {m.method:8s} -> P@5={m.precision_at_5:.4f} P@10={m.precision_at_10:.4f} "
            f"R@5={m.recall_at_5:.4f} R@10={m.recall_at_10:.4f} "
            f"NDCG@5={m.ndcg_at_5:.4f} NDCG@10={m.ndcg_at_10:.4f} MRR={m.mrr:.4f}"
        )
    exp = report.explanation_evaluation
    print(
        f"Explanations ({exp.total_evaluated}): "
        f"grounded={exp.groundedness_rate:.2%}, correct={exp.correctness_rate:.2%}, "
        f"complete={exp.completeness_rate:.2%}, unsupported={exp.unsupported_claim_rate:.2%}"
    )
    print(f"Reports saved to: {settings.EVALUATION_DIR / 'reports'}")


if __name__ == "__main__":
    main()
