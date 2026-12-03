"""Pydantic v2 schemas for the LLM tool-calling career agent."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AgentChatRequest(BaseModel):
    candidate_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    message: str = Field(min_length=1, max_length=4000)


class ToolExecutionRecord(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: str = "success"
    summary: str = ""


class AgentJobRecommendationItem(BaseModel):
    job_id: str
    title: str
    company: str
    location: str
    work_mode: str
    employment_type: str
    application_url: str
    salary_text: str | None = None
    match_score: float = Field(ge=0.0, le=100.0)
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    reason: str
    gap_summary: str
    is_demo: bool = True


class AgentStructuredOutput(BaseModel):
    """Structured schema enforced on the agent's final response."""

    intent: str = Field(
        description="Classified intent e.g. job_recommendation, preference_update, skill_gap_analysis, job_detail, general_guidance"
    )
    agent_message: str = Field(
        description="Helpful, grounded response based strictly on tool outputs and database records."
    )
    recommended_jobs: list[AgentJobRecommendationItem] = Field(default_factory=list)
    follow_up_suggestion: str = Field(
        default="Ask me to explain any job match in detail, refine your preferences, or save a role to your shortlist."
    )


class AgentChatResponse(BaseModel):
    conversation_id: uuid.UUID
    candidate_id: uuid.UUID
    intent: str
    agent_message: str
    recommended_jobs: list[AgentJobRecommendationItem] = Field(default_factory=list)
    follow_up_suggestion: str
    tool_executions: list[ToolExecutionRecord] = Field(default_factory=list)
    fallback_used: bool = False
    active_preferences_snapshot: dict[str, Any] = Field(default_factory=dict)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    intent: str | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
    follow_up_suggestion: str | None = None
    fallback_used: bool = False
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut] = Field(default_factory=list)
