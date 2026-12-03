"""Initial schema with pgvector and PostgreSQL FTS support.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-03
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    uuid_type = postgresql.UUID(as_uuid=True) if is_pg else sa.String(36)
    json_type = postgresql.JSONB(astext_type=sa.Text()) if is_pg else sa.JSON()
    tsvector_type = postgresql.TSVECTOR() if is_pg else sa.Text()
    vector_type = Vector(384) if is_pg else sa.Text()

    op.create_table(
        "candidates",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("full_name", sa.String(200), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_candidates_email", "candidates", ["email"])

    op.create_table(
        "candidate_profiles",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column(
            "candidate_id",
            uuid_type,
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            unique=True,
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("university", sa.String(255), nullable=True),
        sa.Column("graduation_year", sa.Integer(), nullable=True),
        sa.Column("years_of_experience", sa.Float(), nullable=True),
        sa.Column("experience_level", sa.String(64), nullable=True),
        sa.Column("education", json_type, nullable=False),
        sa.Column("technical_skills", json_type, nullable=False),
        sa.Column("programming_languages", json_type, nullable=False),
        sa.Column("frameworks_technologies", json_type, nullable=False),
        sa.Column("projects", json_type, nullable=False),
        sa.Column("work_experience", json_type, nullable=False),
        sa.Column("internship_experience", json_type, nullable=False),
        sa.Column("research_experience", json_type, nullable=False),
        sa.Column("domains_of_interest", json_type, nullable=False),
        sa.Column("target_roles", json_type, nullable=False),
        sa.Column("resume_source_filename", sa.String(255), nullable=True),
        sa.Column("resume_parsed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_candidate_profiles_candidate_id", "candidate_profiles", ["candidate_id"])
    op.create_index("ix_candidate_profiles_experience_level", "candidate_profiles", ["experience_level"])

    op.create_table(
        "candidate_preferences",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column(
            "candidate_id",
            uuid_type,
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            unique=True,
            nullable=False,
        ),
        sa.Column("target_roles", json_type, nullable=False),
        sa.Column("preferred_locations", json_type, nullable=False),
        sa.Column("work_mode_preference", sa.String(32), nullable=True),
        sa.Column("employment_types", json_type, nullable=False),
        sa.Column("preferred_industries", json_type, nullable=False),
        sa.Column("min_salary", sa.Integer(), nullable=True),
        sa.Column("excluded_categories", json_type, nullable=False),
        sa.Column("career_interests", json_type, nullable=False),
        sa.Column("additional_preferences", json_type, nullable=False),
        sa.Column("preference_history", json_type, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_candidate_preferences_candidate_id", "candidate_preferences", ["candidate_id"])

    op.create_table(
        "jobs",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("external_id", sa.String(128), unique=True, nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("company", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("required_skills", json_type, nullable=False),
        sa.Column("preferred_skills", json_type, nullable=False),
        sa.Column("experience_requirements", sa.String(255), nullable=False),
        sa.Column("min_experience_years", sa.Float(), nullable=True),
        sa.Column("experience_level", sa.String(64), nullable=False),
        sa.Column("category", sa.String(128), nullable=False),
        sa.Column("location", sa.String(255), nullable=False),
        sa.Column("employment_type", sa.String(64), nullable=False),
        sa.Column("work_mode", sa.String(32), nullable=False),
        sa.Column("salary_min", sa.Integer(), nullable=True),
        sa.Column("salary_max", sa.Integer(), nullable=True),
        sa.Column("salary_currency", sa.String(16), nullable=True),
        sa.Column("salary_text", sa.String(128), nullable=True),
        sa.Column("application_url", sa.String(512), nullable=False),
        sa.Column("posted_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(64), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("search_text", sa.Text(), nullable=False),
        sa.Column("search_vector", tsvector_type, nullable=True),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_jobs_external_id", "jobs", ["external_id"])
    op.create_index("ix_jobs_title", "jobs", ["title"])
    op.create_index("ix_jobs_company", "jobs", ["company"])
    op.create_index("ix_jobs_category", "jobs", ["category"])
    op.create_index("ix_jobs_work_mode", "jobs", ["work_mode"])
    op.create_index("ix_jobs_category_work_mode", "jobs", ["category", "work_mode"])
    op.create_index("ix_jobs_employment_type", "jobs", ["employment_type"])
    op.create_index("ix_jobs_location", "jobs", ["location"])
    op.create_index("ix_jobs_experience_level", "jobs", ["experience_level"])
    op.create_index("ix_jobs_content_hash", "jobs", ["content_hash"])
    if is_pg:
        op.create_index(
            "ix_jobs_search_vector",
            "jobs",
            ["search_vector"],
            postgresql_using="gin",
        )

    op.create_table(
        "job_embeddings",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column(
            "job_id",
            uuid_type,
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            unique=True,
            nullable=False,
        ),
        sa.Column("model_name", sa.String(200), nullable=False),
        sa.Column("dimension", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("embedding", vector_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_job_embeddings_job_id", "job_embeddings", ["job_id"])
    op.create_index("ix_job_embeddings_content_hash", "job_embeddings", ["content_hash"])
    if is_pg:
        op.create_index(
            "ix_job_embeddings_hnsw",
            "job_embeddings",
            ["embedding"],
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        )

    op.create_table(
        "saved_jobs",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column(
            "candidate_id",
            uuid_type,
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id",
            uuid_type,
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("candidate_id", "job_id", name="uq_saved_jobs_candidate_job"),
    )
    op.create_index("ix_saved_jobs_candidate_saved_at", "saved_jobs", ["candidate_id", "saved_at"])

    op.create_table(
        "conversations",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column(
            "candidate_id",
            uuid_type,
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conversations_candidate_updated", "conversations", ["candidate_id", "updated_at"])

    op.create_table(
        "messages",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column(
            "conversation_id",
            uuid_type,
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(64), nullable=True),
        sa.Column("tool_calls", json_type, nullable=False),
        sa.Column("recommendations", json_type, nullable=False),
        sa.Column("follow_up_suggestion", sa.Text(), nullable=True),
        sa.Column("fallback_used", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_messages_conversation_created", "messages", ["conversation_id", "created_at"])

    op.create_table(
        "evaluation_queries",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("query_key", sa.String(64), unique=True, nullable=False),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("category", sa.String(128), nullable=False),
        sa.Column("candidate_context", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_evaluation_queries_query_key", "evaluation_queries", ["query_key"])

    op.create_table(
        "evaluation_judgments",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column(
            "query_id",
            uuid_type,
            sa.ForeignKey("evaluation_queries.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id",
            uuid_type,
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("relevance_grade", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.UniqueConstraint("query_id", "job_id", name="uq_eval_judgment_query_job"),
    )
    op.create_index("ix_eval_judgments_query_id", "evaluation_judgments", ["query_id"])


def downgrade() -> None:
    op.drop_table("evaluation_judgments")
    op.drop_table("evaluation_queries")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("saved_jobs")
    op.drop_table("job_embeddings")
    op.drop_table("jobs")
    op.drop_table("candidate_preferences")
    op.drop_table("candidate_profiles")
    op.drop_table("candidates")
