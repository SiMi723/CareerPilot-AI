"""Tests for LLM agent tool execution, invalid tool inputs, persistent memory, and fallback."""

from __future__ import annotations

import uuid
from unittest.mock import patch

from app.agent.agent import CareerAgentService
from app.agent.tools import AgentToolExecutor
from app.models.candidate import Candidate, CandidatePreference, CandidateProfile
from app.schemas.agent import AgentJobRecommendationItem, AgentStructuredOutput


def test_agent_tool_executor_and_invalid_inputs(db_session, sample_jobs_ingested):
    cand = Candidate(id=uuid.uuid4(), full_name="Agent Tester")
    db_session.add(cand)
    db_session.flush()
    db_session.add(
        CandidateProfile(
            candidate_id=cand.id,
            technical_skills=["Python", "FastAPI", "LLM", "RAG"],
        )
    )
    db_session.add(CandidatePreference(candidate_id=cand.id))
    db_session.commit()

    executor = AgentToolExecutor(db=db_session, candidate_id=cand.id)

    # Valid update_preferences
    upd = executor.execute(
        "update_preferences",
        {"preference_field": "work_mode_preference", "new_value": "remote"},
    )
    assert upd["status"] == "success"
    assert upd["preferences"]["work_mode_preference"] == "remote"

    # Invalid preference_field
    bad_upd = executor.execute(
        "update_preferences",
        {"preference_field": "nonexistent_field", "new_value": "foo"},
    )
    assert bad_upd["status"] == "error"

    # Invalid search_jobs (limit out of range)
    bad_search = executor.execute("search_jobs", {"query": "Python", "limit": 999})
    assert bad_search["status"] == "validation_error"

    # Unknown tool
    unknown = executor.execute("drop_table_sql", {})
    assert unknown["status"] == "error"

    # Valid recommend_jobs -> save_job -> explain_match -> get_job_details
    recs = executor.execute("recommend_jobs", {"query": "LLM RAG", "limit": 3})
    assert recs["status"] == "success"
    assert len(recs["recommendations"]) >= 1
    top_job_id = recs["recommendations"][0]["job_id"]

    details = executor.execute("get_job_details", {"job_id": top_job_id})
    assert details["status"] == "success"

    explain = executor.execute("explain_match", {"job_id": top_job_id})
    assert explain["status"] == "success"
    assert 0 <= explain["match_score"] <= 100

    saved = executor.execute("save_job", {"job_id": top_job_id})
    assert saved["status"] == "saved"


def test_persistent_memory_across_separate_conversations(client, db_session, sample_jobs_ingested):
    cand_resp = client.post("/api/v1/candidates", json={"full_name": "Memory User"})
    cid = cand_resp.json()["id"]
    client.put(
        f"/api/v1/candidates/{cid}",
        json={"technical_skills": ["Python", "NLP", "Sentence Transformers", "RAG"]},
    )

    # Conversation 1: state remote internship & NLP preference
    chat1 = client.post(
        "/api/v1/agent/chat",
        json={
            "candidate_id": cid,
            "message": "I prefer remote internships and I am interested in NLP.",
        },
    )
    assert chat1.status_code == 200
    body1 = chat1.json()
    assert body1["fallback_used"] is True
    assert body1["active_preferences_snapshot"]["work_mode_preference"] == "remote"
    assert "internship" in body1["active_preferences_snapshot"]["employment_types"]
    assert "NLP" in body1["active_preferences_snapshot"]["career_interests"]

    # Conversation 2 (brand new conversation_id=None): preferences must still be loaded from PostgreSQL
    chat2 = client.post(
        "/api/v1/agent/chat",
        json={
            "candidate_id": cid,
            "message": "Find some opportunities for me.",
        },
    )
    assert chat2.status_code == 200
    body2 = chat2.json()
    assert body2["conversation_id"] != body1["conversation_id"]
    assert body2["active_preferences_snapshot"]["work_mode_preference"] == "remote"
    assert "NLP" in body2["active_preferences_snapshot"]["career_interests"]


def test_agent_mocked_gemini_mode(db_session, sample_jobs_ingested):
    cand = Candidate(id=uuid.uuid4(), full_name="Mocked Gemini User")
    db_session.add(cand)
    db_session.flush()
    db_session.add(CandidateProfile(candidate_id=cand.id, technical_skills=["Python", "RAG"]))
    db_session.add(CandidatePreference(candidate_id=cand.id))
    db_session.commit()

    fake_output = AgentStructuredOutput(
        intent="job_recommendation",
        agent_message="Found top Python RAG roles via Gemini tool calling.",
        recommended_jobs=[
            AgentJobRecommendationItem(
                job_id="fake-id-should-be-filtered-if-not-in-tools",
                title="Fake Job",
                company="Fake Co",
                location="Nowhere",
                work_mode="remote",
                employment_type="internship",
                application_url="https://example.com",
                match_score=99.0,
                reason="Test",
                gap_summary="None",
            )
        ],
    )

    with patch("app.agent.agent.get_settings") as mock_settings, patch.object(
        CareerAgentService, "_run_gemini_agent", return_value=fake_output
    ):
        mock_settings.return_value.has_gemini_key = True
        res = CareerAgentService().chat(
            db=db_session,
            candidate_id=cand.id,
            user_message="Find AI jobs",
        )
        assert res.fallback_used is False
        assert res.intent == "job_recommendation"
