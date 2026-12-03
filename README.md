# CareerPilot AI — Personalised AI Career Agent

CareerPilot AI is a full-stack, LLM-powered career discovery and recommendation platform built for university students, fresh graduates, and early-career engineers. It combines **PDF/DOCX resume intelligence**, **persistent PostgreSQL preference memory**, **pgvector + PostgreSQL FTS hybrid retrieval**, **explainable multi-factor ranking**, **Google Gemini tool calling**, and an **offline IR evaluation suite**.

---

## 1. Problem Statement

Early-career candidates and students rarely know the exact keyword titles companies use across internships, graduate roles, and AI/backend openings. Traditional job boards rely on brittle keyword filters, forget user preferences between sessions, and fail to explain *why* a role fits or *which skills* a candidate is missing. CareerPilot AI solves this by acting as a stateful, grounded career agent backed by vector search and structured candidate profiling.

---

## 2. Architecture Diagram

```mermaid
flowchart LR
    UI["Next.js App Router Frontend\n(Dashboard, Profile, Jobs, Agent Chat, Saved, Eval)"] -->|REST JSON / Multipart| API["FastAPI Backend\n(/api/v1/* + Rate Limiter + CORS)"]

    subgraph Services["Core Backend Services"]
        RP["Resume Parser\n(PyMuPDF / python-docx + Gemini Structured Output)"]
        JI["Job Ingestion Pipeline\n(CSV/API Normalize, Hash Dedup, Batch Embed)"]
        SS["Hybrid Search Engine\n(pgvector Cosine + PG FTS + Skill Match + RRF)"]
        RK["Personalised Ranking Engine\n(45% Semantic, 30% Skill, 15% Keyword, 10% Prefs)"]
        EV["Evaluation Module\n(P@K, R@K, NDCG@K, MRR, Groundedness)"]
    end

    subgraph AgentLayer["AI Career Agent"]
        AG["CareerAgentService\n(Gemini Function Calling + Fallback Mode)"]
        TL["7 Validated Tools\n(parse_resume, search_jobs, get_job_details,\nupdate_preferences, recommend_jobs, save_job, explain_match)"]
        MEM["MemoryService\n(Persistent Preferences & Chat History)"]
    end

    DB[("PostgreSQL 16 + pgvector\n(HNSW Vector Index + GIN FTS Index)")]
    ST["Sentence Transformers\n(all-MiniLM-L6-v2, 384d)"]
    GM["Google Gemini API\n(google-genai SDK)"]

    API --> RP
    API --> JI
    API --> SS
    API --> RK
    API --> EV
    API --> AG

    AG <--> TL
    AG <--> MEM
    AG <--> GM
    RP <--> GM
    JI --> ST
    SS --> ST
    TL --> SS
    TL --> RK
    TL --> MEM
    SS <--> DB
    JI --> DB
    MEM <--> DB
    EV <--> DB
```

---

## 3. Core Concepts Explained

| Concept | Role in CareerPilot AI |
|---|---|
| **Keyword Search** | Matches exact or stemmed lexical tokens via PostgreSQL Full-Text Search (`plainto_tsquery` + `ts_rank_cd` over a GIN-indexed `tsvector`). Fast and precise for exact stack names (`FastAPI`, `pgvector`), but misses synonyms. |
| **Semantic Search** | Encodes job postings and candidate queries into 384-dim L2-normalized vectors (`all-MiniLM-L6-v2`) and retrieves nearest neighbors via `pgvector` cosine distance (`<=>`) with an HNSW index. Captures conceptual similarity (`LLM agents` <-> `function calling workflows`). |
| **Hybrid Search** | Combines dense vector retrieval, PostgreSQL FTS, and skill overlap using **Reciprocal Rank Fusion (RRF)** (`k=60`) plus structured SQL filters (`work_mode`, `location`, `employment_type`, `experience_level`). |
| **Retrieval** | Stage 1: Efficiently narrows the full job database down to the top-K relevant candidates (`SemanticSearchService.retrieve`). |
| **Reranking** | Stage 2: Evaluates retrieved candidates with the candidate's full profile, deal-breakers, and weighted heuristic scoring (`RankingService.rank_candidates`) to compute a `0–100` match score and human-readable explanations. |
| **RAG (Retrieval-Augmented Generation)** | Grounding LLM responses strictly in real database records retrieved during the request (`Candidate`, `CandidatePreference`, `Job`) so the model never invents job IDs, URLs, or salaries. |
| **Tool Calling** | Allowing Gemini (via `google-genai` `FunctionDeclaration` schemas) to autonomously invoke validated Python backend functions (`update_preferences`, `recommend_jobs`, `save_job`, etc.) in a bounded loop. |
| **Persistent Agent Memory** | Separating durable user preferences (`candidate_preferences` table + audit history) from ephemeral conversation turns (`conversations` / `messages` tables) in PostgreSQL so preferences persist across separate sessions. |

---

## 4. Technology Stack

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Lucide Icons, Recharts, Vitest + React Testing Library.
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PyMuPDF, `python-docx`, `slowapi`, `tenacity`.
- **Database:** PostgreSQL 16 with `pgvector` (HNSW cosine index) and native `TSVECTOR` (GIN FTS index).
- **AI / ML:** Official `google-genai` SDK (`gemini-2.5-flash`), `sentence-transformers` (`sentence-transformers/all-MiniLM-L6-v2`, auto-detected 384 dimensions).
- **Infrastructure:** Docker, Docker Compose, Pytest.

---

## 5. Features & System Workflow

1. **Resume Upload & Candidate Profiling (`/profile`)**: Upload `.pdf` or `.docx` (validated by extension, magic header, and size limit). Text is extracted in memory (raw files are never stored on disk or exposed), parsed via Gemini structured output (or deterministic fallback), and shown for candidate review/editing before saving to PostgreSQL.
2. **Job Ingestion Pipeline (`backend/app/services/job_ingestion.py`)**: Validates CSV/API records, normalizes fields, extracts skills, computes SHA-256 `content_hash` to skip duplicate jobs and avoid regenerating embeddings on unchanged postings, updates PostgreSQL `tsvector`, and stores `pgvector` embeddings. Includes 126 clearly labelled `DEMO` postings across 9 categories plus `data/jobs_template.csv`.
3. **Hybrid Semantic Search (`/jobs`)**: Supports `hybrid`, `semantic`, and `keyword` modes with filters for role, location, work mode, employment type, experience level, and required skills, plus pagination.
4. **Explainable Personalised Ranking (`backend/app/services/ranking_service.py`)**:
   - **Default Formula:** `0.45 * semantic + 0.30 * skill_overlap + 0.15 * keyword + 0.10 * preference_fit` (configurable via env vars, normalized to `0–100`).
   - **Disclaimer:** Match scores are heuristic relevance indicators, not hiring probabilities.
   - Displays matching skills, missing required skills, relevant candidate experience, location fit, and grounded suitability/gap explanations.
5. **LLM-Powered Career Agent (`/assistant`)**: Uses Gemini function calling across 7 validated tools (`parse_resume`, `search_jobs`, `get_job_details`, `update_preferences`, `recommend_jobs`, `save_job`, `explain_match`) with a bounded 5-step execution loop, Pydantic output validation, and a deterministic fallback mode when `GEMINI_API_KEY` is absent.
6. **Persistent Memory**: Preferences set in chat or the profile UI persist in PostgreSQL (`candidate_preferences`) and are automatically loaded into every new conversation thread.
7. **Saved Jobs Shortlist (`/saved`)** & **Evaluation Dashboard (`/evaluation`)**.

---

## 6. Database Schema

10 relational tables managed via Alembic (`backend/migrations/versions/0001_initial_schema.py`):
- `candidates` — Candidate identity (`UUID`, `full_name`, `email`).
- `candidate_profiles` — Education, university, graduation year, skills, projects, work/internship/research experience.
- `candidate_preferences` — Target roles, preferred locations, work mode, employment types, industries, min salary, excluded categories, career interests, and `preference_history`.
- `jobs` — Normalized job postings with `content_hash` and GIN-indexed `search_vector` (`TSVECTOR`).
- `job_embeddings` — `pgvector` `Vector(384)` column with HNSW `vector_cosine_ops` index.
- `saved_jobs` — Candidate shortlist with unique `(candidate_id, job_id)` constraint.
- `conversations` & `messages` — Persistent multi-turn chat threads storing tool execution logs and grounded recommendations.
- `evaluation_queries` & `evaluation_judgments` — Benchmark queries and manual relevance grades (`0–3`).

---

## 7. API Endpoints

Interactive Swagger/OpenAPI documentation is available at `http://localhost:8000/docs`.

- `GET /health` — DB, pgvector, embedding model, LLM mode, and job inventory check.
- `GET /api/v1/candidates`, `POST /api/v1/candidates`, `GET /api/v1/candidates/{id}`, `PUT /api/v1/candidates/{id}`
- `POST /api/v1/candidates/{id}/resume` — Multipart PDF/DOCX resume extraction & parsing.
- `GET /api/v1/jobs`, `GET /api/v1/jobs/{id}`, `GET /api/v1/jobs/search`, `POST /api/v1/jobs/import`
- `POST /api/v1/recommendations` — Personalised weighted ranking & explanations.
- `GET /api/v1/preferences/{id}`, `PUT /api/v1/preferences/{id}`, `DELETE /api/v1/preferences/{id}`
- `POST /api/v1/agent/chat`, `GET /api/v1/agent/candidates/{id}/conversations`, `GET /api/v1/agent/conversations/{id}`, `GET /api/v1/agent/conversations/{id}/messages`
- `POST /api/v1/saved-jobs`, `GET /api/v1/saved-jobs/{id}`, `DELETE /api/v1/saved-jobs/{saved_job_id}`
- `GET /api/v1/evaluation/metrics`, `POST /api/v1/evaluation/run`

---

## 8. Evaluation Methodology & Measured Results

The offline benchmark (`data/evaluation_queries.json`) evaluates 9 candidate queries against 126 labelled `DEMO` postings across all 9 categories using `sentence-transformers/all-MiniLM-L6-v2` (384d).

Actual results generated by running `python evaluation/run_evaluation.py` (saved to `evaluation/reports/latest_evaluation.json` and `evaluation/reports/latest_evaluation.md`):

| Method | P@5 | P@10 | R@5 | R@10 | NDCG@5 | NDCG@10 | MRR |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Keyword** | 0.5556 | 0.5333 | 0.3265 | 0.6235 | 0.7018 | 0.7241 | 0.8519 |
| **Semantic (`all-MiniLM-L6-v2`)** | 0.6000 | 0.5000 | 0.3553 | 0.5884 | 0.6932 | 0.7186 | 0.8556 |
| **Hybrid (RRF Fusion)** | **0.6000** | 0.5000 | **0.3581** | 0.5856 | **0.7242** | **0.7274** | **0.8556** |

**Deterministic Explanation Grounding Checks (18 explanations evaluated):**
- Groundedness Rate: **100.00%**
- Correctness Rate: **100.00%**
- Completeness Rate: **100.00%**
- Unsupported Claim Rate: **0.00%**

---

## 9. Running Locally & With Docker

### Option A: Docker Compose (Recommended)

```bash
cp .env.example .env
# Optional: add your GEMINI_API_KEY in .env (runs in documented fallback mode if omitted)
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API & Swagger Docs: `http://localhost:8000/docs`
- PostgreSQL + pgvector: `localhost:5432`

### Option B: Local Development

1. **Database:** Start PostgreSQL 16 with `pgvector` enabled (`CREATE EXTENSION IF NOT EXISTS vector;`) and configure `DATABASE_URL` in `.env`.
2. **Backend:**
   ```bash
   cd backend
   pip install -r requirements.txt
   alembic upgrade head
   python scripts/seed_demo.py
   uvicorn app.main:app --reload --port 8000
   ```
3. **Frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
4. **Tests & Evaluation:**
   ```bash
   python -m pytest backend/tests -v
   cd frontend && npm test
   python evaluation/run_evaluation.py
   ```

---

## 10. Environment Variables

See `.env.example` for all variables:
- `DATABASE_URL` — PostgreSQL + psycopg connection string.
- `GEMINI_API_KEY` — Google Gemini API key (leave empty to use deterministic fallback).
- `GEMINI_MODEL` — Defaults to `gemini-2.5-flash`.
- `EMBEDDING_MODEL` — Defaults to `sentence-transformers/all-MiniLM-L6-v2`.
- `RANK_WEIGHT_SEMANTIC`, `RANK_WEIGHT_SKILL`, `RANK_WEIGHT_KEYWORD`, `RANK_WEIGHT_PREFERENCE` — Ranking formula weights.
- `NEXT_PUBLIC_API_URL` — Backend base URL for Next.js frontend.

---

## 11. Deployment Instructions

- **Backend (Render / Railway / Fly.io / Cloud Run):** Build `backend/Dockerfile`, attach a managed PostgreSQL instance with `pgvector` (e.g., Supabase, Neon, or Cloud SQL), set `DATABASE_URL`, `GEMINI_API_KEY`, and `CORS_ORIGINS`, and run `alembic upgrade head && python scripts/seed_demo.py` on release.
- **Frontend (Vercel / Cloud Run):** Deploy `frontend/` with `NEXT_PUBLIC_API_URL` pointing to the hosted FastAPI URL.

---

## 12. Known Limitations & Future Improvements

- **Single-User Demo Profile:** The initial release uses a browser-persisted demo candidate session rather than multi-tenant OAuth/JWT authentication; it should not be exposed as a multi-user production service without adding user authentication and row-level authorization.
- **Demo Job Dataset:** Pre-seeded postings are clearly labelled `DEMO` postings. Real vacancies can be imported via `data/jobs_template.csv` or connected through `JobIngestionService`.
- **Future Improvements:** Add user authentication (JWT/OAuth), automated external ATS connectors (Greenhouse/Lever APIs), cross-encoder reranking (`ms-marco-MiniLM`), and streaming SSE responses for the AI agent chat.
