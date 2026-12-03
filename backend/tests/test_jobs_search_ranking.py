"""Tests for job ingestion, deduplication, embedding reuse, search, ranking, and saved jobs."""

from __future__ import annotations

import uuid

from app.models.candidate import Candidate, CandidatePreference, CandidateProfile
from app.schemas.job import JobSearchFilters
from app.services.job_ingestion import JobIngestionService
from app.services.ranking_service import RankingService
from app.services.semantic_search import SemanticSearchService


def test_job_ingestion_deduplication_and_embedding_reuse(db_session, fast_embedder):
    svc = JobIngestionService(embedding_service=fast_embedder)
    rows = [
        {
            "external_id": "DUP-001",
            "title": "AI Engineer",
            "company": "DemoCo",
            "description": "Build LLM and RAG services using Python and FastAPI.",
            "required_skills": "Python|FastAPI|RAG",
            "location": "Remote",
            "work_mode": "remote",
            "employment_type": "full-time",
        },
        {
            "external_id": "DUP-001",
            "title": "AI Engineer",
            "company": "DemoCo",
            "description": "Build LLM and RAG services using Python and FastAPI.",
            "required_skills": "Python|FastAPI|RAG",
            "location": "Remote",
            "work_mode": "remote",
            "employment_type": "full-time",
        },
    ]
    first = svc.ingest_records(db_session, rows)
    assert first.inserted == 1
    assert first.skipped_duplicates == 1
    assert first.embeddings_generated == 1

    # Re-ingest identical record -> must reuse existing embedding without regenerating
    second = svc.ingest_records(db_session, [rows[0]])
    assert second.inserted == 0
    assert second.skipped_duplicates == 1
    assert second.embeddings_generated == 0
    assert second.embeddings_reused == 1


def test_hybrid_search_filtering_and_ranking(db_session, fast_embedder, sample_jobs_ingested):
    search = SemanticSearchService(embedding_service=fast_embedder)
    results = search.retrieve(
        db=db_session,
        query="Python LLM RAG internship",
        candidate_skills=["Python", "LLM", "RAG", "FastAPI"],
        filters=JobSearchFilters(work_mode="remote", employment_type="internship"),
        mode="hybrid",
        top_k=10,
    )
    assert len(results) == 1
    assert results[0].job.external_id == "TEST-AI-001"

    cand = Candidate(id=uuid.uuid4(), full_name="Tester")
    cand.profile = CandidateProfile(
        candidate_id=cand.id,
        technical_skills=["Python", "LLM", "RAG", "FastAPI"],
        target_roles=["AI Engineer"],
    )
    cand.preferences = CandidatePreference(
        candidate_id=cand.id,
        preferred_locations=["Bangalore"],
        work_mode_preference="remote",
        employment_types=["internship"],
        excluded_categories=["Data Analytics"],
    )

    all_res = search.retrieve(
        db=db_session,
        query="Python AI RAG FastAPI",
        candidate_skills=["Python", "LLM", "RAG", "FastAPI"],
        mode="hybrid",
        top_k=10,
    )
    ranked = RankingService().rank_candidates(all_res, cand, limit=10)
    # Excluded category 'Data Analytics' must be filtered out
    assert all(r.job.category != "Data Analytics" for r in ranked)
    assert ranked[0].job.external_id == "TEST-AI-001"
    assert 0.0 <= ranked[0].match_score <= 100.0
    assert "Python" in ranked[0].matching_skills


def test_saved_jobs_crud_endpoints(client, db_session, sample_jobs_ingested):
    cand_resp = client.post("/api/v1/candidates", json={"full_name": "Shortlist User"})
    cid = cand_resp.json()["id"]

    jobs_resp = client.get("/api/v1/jobs")
    assert jobs_resp.status_code == 200
    job_id = jobs_resp.json()["items"][0]["id"]

    save_resp = client.post(
        "/api/v1/saved-jobs",
        json={"candidate_id": cid, "job_id": job_id, "match_score": 84.5},
    )
    assert save_resp.status_code == 201
    saved_id = save_resp.json()["id"]

    list_resp = client.get(f"/api/v1/saved-jobs/{cid}")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    del_resp = client.delete(f"/api/v1/saved-jobs/{saved_id}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/v1/saved-jobs/{cid}").json() == []
