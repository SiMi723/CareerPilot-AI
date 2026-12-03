"""Tests for resume extraction (PDF/DOCX), validation, and candidate profile CRUD."""

from __future__ import annotations

import io
from unittest.mock import patch

import fitz
import pytest
from docx import Document

from app.schemas.candidate import ResumeExtractionResult
from app.services.resume_parser import (
    ResumeValidationError,
    extract_text_from_resume_bytes,
    parse_resume_text,
    validate_resume_upload,
)


def _make_sample_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    return doc.tobytes()


def _make_sample_docx(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_pdf_and_docx_extraction():
    pdf_bytes = _make_sample_pdf(
        "Priya Sharma\npriya@example.com\nUniversity of Delhi\nSkills: Python, FastAPI, PostgreSQL, RAG, LLM"
    )
    pdf_text = extract_text_from_resume_bytes("resume.pdf", pdf_bytes)
    assert "Priya Sharma" in pdf_text
    assert "FastAPI" in pdf_text

    docx_bytes = _make_sample_docx(
        [
            "Rohan Verma",
            "rohan@example.com",
            "Indian Institute of Technology Bombay",
            "Projects",
            "- Semantic Search Engine | Python, pgvector, Sentence Transformers",
        ]
    )
    docx_text = extract_text_from_resume_bytes("cv.docx", docx_bytes)
    assert "Rohan Verma" in docx_text
    assert "Semantic Search Engine" in docx_text


def test_resume_validation_rejects_bad_files():
    with pytest.raises(ResumeValidationError):
        validate_resume_upload("malware.exe", b"MZ12345")

    with pytest.raises(ResumeValidationError):
        validate_resume_upload("fake.pdf", b"not-a-pdf-header")

    with pytest.raises(ResumeValidationError):
        validate_resume_upload("empty.pdf", b"")


def test_resume_parser_fallback_and_mocked_gemini():
    sample_text = (
        "Ananya Nair\nananya.nair@uni.edu\nNational Institute of Technology\n"
        "B.Tech Computer Science 2026\n"
        "Skills: Python, TypeScript, FastAPI, PostgreSQL, RAG, LLM, Docker\n"
        "Projects\n- AI Career Agent | Python, FastAPI, pgvector"
    )
    parsed, method, fallback = parse_resume_text(sample_text)
    assert fallback is True
    assert method == "deterministic_fallback"
    assert parsed.email == "ananya.nair@uni.edu"
    assert "Python" in parsed.programming_languages
    assert "FastAPI" in parsed.frameworks_technologies

    mocked = ResumeExtractionResult(
        full_name="Ananya Nair",
        email="ananya.nair@uni.edu",
        technical_skills=["Python", "RAG", "FastAPI"],
    )
    with patch("app.services.resume_parser.get_settings") as mock_settings, patch(
        "app.services.resume_parser._call_gemini_resume_parser", return_value=mocked
    ):
        mock_settings.return_value.has_gemini_key = True
        parsed_llm, method_llm, fb_llm = parse_resume_text(sample_text)
        assert fb_llm is False
        assert method_llm == "gemini_structured"
        assert parsed_llm.full_name == "Ananya Nair"


def test_candidate_profile_and_resume_endpoint(client):
    create_resp = client.post("/api/v1/candidates", json={"full_name": "Demo User", "email": "demo@example.com"})
    assert create_resp.status_code == 201
    cid = create_resp.json()["id"]

    pdf_bytes = _make_sample_pdf(
        "Demo User\ndemo@example.com\nState University\nSkills: Python, FastAPI, PostgreSQL, LLM"
    )
    upload_resp = client.post(
        f"/api/v1/candidates/{cid}/resume",
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 200
    body = upload_resp.json()
    assert body["requires_confirmation"] is True
    assert "Python" in body["extracted_profile"]["technical_skills"]

    update_resp = client.put(
        f"/api/v1/candidates/{cid}",
        json={
            "full_name": "Demo User Updated",
            "technical_skills": ["Python", "FastAPI", "RAG"],
            "target_roles": ["AI Engineer"],
        },
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["full_name"] == "Demo User Updated"
    assert update_resp.json()["profile_completion"] > 0
