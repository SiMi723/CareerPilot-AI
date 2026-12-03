"""PostgreSQL-backed persistent memory for candidate profile, preferences, and conversations."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import sanitize_single_line, sanitize_string_list
from app.models.candidate import Candidate, CandidatePreference, CandidateProfile
from app.models.conversation import Conversation, Message
from app.schemas.candidate import CandidatePreferencesUpdate

ALLOWED_PREFERENCE_FIELDS = {
    "target_roles",
    "preferred_locations",
    "work_mode_preference",
    "employment_types",
    "preferred_industries",
    "min_salary",
    "excluded_categories",
    "career_interests",
    "additional_preferences",
}


class MemoryService:
    """Manages persistent candidate preferences and conversation history in PostgreSQL."""

    def get_or_create_preferences(
        self, db: Session, candidate_id: uuid.UUID
    ) -> CandidatePreference:
        prefs = db.scalars(
            select(CandidatePreference).where(CandidatePreference.candidate_id == candidate_id)
        ).first()
        if prefs is None:
            prefs = CandidatePreference(candidate_id=candidate_id)
            db.add(prefs)
            db.commit()
            db.refresh(prefs)
        return prefs

    def update_preferences(
        self,
        db: Session,
        candidate_id: uuid.UUID,
        update: CandidatePreferencesUpdate,
        source: str = "api",
    ) -> CandidatePreference:
        prefs = self.get_or_create_preferences(db, candidate_id)
        data = update.model_dump(exclude_unset=True)
        changes: dict[str, Any] = {}

        for field, value in data.items():
            if field not in ALLOWED_PREFERENCE_FIELDS or value is None:
                continue
            if isinstance(value, list):
                cleaned = sanitize_string_list(value)
                setattr(prefs, field, cleaned)
                changes[field] = cleaned
            elif field == "work_mode_preference":
                cleaned_mode = sanitize_single_line(str(value), 32).lower()
                setattr(prefs, field, cleaned_mode)
                changes[field] = cleaned_mode
            else:
                setattr(prefs, field, value)
                changes[field] = value

        if changes:
            history = list(prefs.preference_history or [])
            history.append(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "source": source,
                    "changes": changes,
                }
            )
            prefs.preference_history = history[-30:]

        db.commit()
        db.refresh(prefs)
        return prefs

    def update_single_preference(
        self,
        db: Session,
        candidate_id: uuid.UUID,
        field: str,
        value: Any,
        source: str = "agent_tool",
    ) -> CandidatePreference:
        if field not in ALLOWED_PREFERENCE_FIELDS:
            raise ValueError(
                f"Unsupported preference field '{field}'. Allowed: {sorted(ALLOWED_PREFERENCE_FIELDS)}"
            )
        payload = CandidatePreferencesUpdate(**{field: value})
        return self.update_preferences(db, candidate_id, payload, source=source)

    def clear_preferences(self, db: Session, candidate_id: uuid.UUID) -> CandidatePreference:
        prefs = self.get_or_create_preferences(db, candidate_id)
        prefs.target_roles = []
        prefs.preferred_locations = []
        prefs.work_mode_preference = None
        prefs.employment_types = []
        prefs.preferred_industries = []
        prefs.min_salary = None
        prefs.excluded_categories = []
        prefs.career_interests = []
        prefs.additional_preferences = {}
        history = list(prefs.preference_history or [])
        history.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": "clear_preferences",
                "changes": "reset_all",
            }
        )
        prefs.preference_history = history[-30:]
        db.commit()
        db.refresh(prefs)
        return prefs

    def get_or_create_conversation(
        self,
        db: Session,
        candidate_id: uuid.UUID,
        conversation_id: uuid.UUID | None = None,
        title: str | None = None,
    ) -> Conversation:
        if conversation_id is not None:
            conv = db.scalars(
                select(Conversation)
                .options(joinedload(Conversation.messages))
                .where(
                    Conversation.id == conversation_id,
                    Conversation.candidate_id == candidate_id,
                )
            ).first()
            if conv is not None:
                return conv

        conv = Conversation(
            candidate_id=candidate_id,
            title=sanitize_single_line(title or "CareerPilot Session", 120),
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return conv

    def append_message(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        intent: str | None = None,
        tool_calls: list[dict[str, Any]] | None = None,
        recommendations: list[dict[str, Any]] | None = None,
        follow_up_suggestion: str | None = None,
        fallback_used: bool = False,
    ) -> Message:
        msg = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            intent=intent,
            tool_calls=tool_calls or [],
            recommendations=recommendations or [],
            follow_up_suggestion=follow_up_suggestion,
            fallback_used=fallback_used,
        )
        db.add(msg)
        conv = db.get(Conversation, conversation_id)
        if conv is not None:
            conv.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(msg)
        return msg

    def build_memory_snapshot(self, db: Session, candidate_id: uuid.UUID) -> dict[str, Any]:
        """Load candidate profile & persistent preferences from PostgreSQL for agent context."""
        candidate = db.scalars(
            select(Candidate)
            .options(joinedload(Candidate.profile), joinedload(Candidate.preferences))
            .where(Candidate.id == candidate_id)
        ).first()
        if candidate is None:
            return {}

        profile: CandidateProfile | None = candidate.profile
        prefs: CandidatePreference | None = candidate.preferences

        return {
            "candidate_id": str(candidate.id),
            "full_name": candidate.full_name,
            "experience_level": profile.experience_level if profile else None,
            "years_of_experience": profile.years_of_experience if profile else None,
            "university": profile.university if profile else None,
            "technical_skills": (profile.technical_skills if profile else [])[:25],
            "programming_languages": (profile.programming_languages if profile else [])[:15],
            "frameworks_technologies": (profile.frameworks_technologies if profile else [])[:20],
            "profile_target_roles": (profile.target_roles if profile else [])[:10],
            "persistent_preferences": {
                "target_roles": prefs.target_roles if prefs else [],
                "preferred_locations": prefs.preferred_locations if prefs else [],
                "work_mode_preference": prefs.work_mode_preference if prefs else None,
                "employment_types": prefs.employment_types if prefs else [],
                "preferred_industries": prefs.preferred_industries if prefs else [],
                "min_salary": prefs.min_salary if prefs else None,
                "excluded_categories": prefs.excluded_categories if prefs else [],
                "career_interests": prefs.career_interests if prefs else [],
            },
        }
