"""CareerPilot AI tool-calling career agent with Gemini + deterministic fallback."""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any

from sqlalchemy.orm import Session
from tenacity import retry, stop_after_attempt, wait_exponential

from app.agent.prompts import CAREER_AGENT_SYSTEM_PROMPT
from app.agent.tools import AgentToolExecutor, build_gemini_tools
from app.core.config import get_settings
from app.core.security import sanitize_text
from app.schemas.agent import (
    AgentChatResponse,
    AgentJobRecommendationItem,
    AgentStructuredOutput,
)
from app.services.memory_service import MemoryService

logger = logging.getLogger(__name__)

MAX_TOOL_ITERATIONS = 5
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)

KNOWN_CITIES = [
    "Bangalore", "Bengaluru", "Hyderabad", "Mumbai", "Pune", "Delhi", "Noida",
    "Gurgaon", "Chennai", "San Francisco", "New York", "Seattle", "Austin",
    "London", "Toronto", "Berlin", "Singapore",
]

KNOWN_INTEREST_TERMS = [
    "NLP", "LLM", "RAG", "AI Engineering", "Machine Learning", "Data Science",
    "Backend Engineering", "Software Engineering", "Data Analytics", "Product Analytics",
    "Python", "FastAPI", "PyTorch", "Research",
]


class CareerAgentService:
    """Orchestrates persistent memory, Gemini tool calling, structured outputs, and fallback."""

    def __init__(self) -> None:
        self.memory_service = MemoryService()

    def chat(
        self,
        db: Session,
        candidate_id: uuid.UUID,
        user_message: str,
        conversation_id: uuid.UUID | None = None,
    ) -> AgentChatResponse:
        cleaned_msg = sanitize_text(user_message, max_length=4000)
        if not cleaned_msg:
            raise ValueError("Message cannot be empty.")

        conv = self.memory_service.get_or_create_conversation(
            db=db,
            candidate_id=candidate_id,
            conversation_id=conversation_id,
            title=cleaned_msg[:60],
        )

        # Load persistent memory & prior turns before processing
        memory_snapshot = self.memory_service.build_memory_snapshot(db, candidate_id)
        if not memory_snapshot:
            raise ValueError(f"Candidate {candidate_id} not found.")

        prior_messages = list(conv.messages)[-10:]

        # Persist the user's message immediately
        self.memory_service.append_message(
            db=db,
            conversation_id=conv.id,
            role="user",
            content=cleaned_msg,
        )

        executor = AgentToolExecutor(db=db, candidate_id=candidate_id)
        settings = get_settings()

        fallback_used = False
        structured: AgentStructuredOutput
        if settings.has_gemini_key:
            try:
                structured = self._run_gemini_agent(
                    cleaned_msg=cleaned_msg,
                    memory_snapshot=memory_snapshot,
                    prior_messages=prior_messages,
                    executor=executor,
                )
            except Exception as exc:
                logger.warning("Gemini agent failed (%s); switching to deterministic fallback.", exc)
                fallback_used = True
                structured = self._run_fallback_agent(
                    cleaned_msg=cleaned_msg,
                    memory_snapshot=memory_snapshot,
                    executor=executor,
                )
        else:
            fallback_used = True
            structured = self._run_fallback_agent(
                cleaned_msg=cleaned_msg,
                memory_snapshot=memory_snapshot,
                executor=executor,
            )

        # Grounding safeguard: ensure returned recommendations exist in tool outputs
        if structured.recommended_jobs and executor.collected_recommendations:
            grounded_recs: list[AgentJobRecommendationItem] = []
            for item in structured.recommended_jobs:
                real_item = executor.collected_recommendations.get(item.job_id)
                if real_item is not None:
                    grounded_recs.append(real_item)
            structured.recommended_jobs = grounded_recs or list(
                executor.collected_recommendations.values()
            )[:5]
        elif not structured.recommended_jobs and executor.collected_recommendations:
            structured.recommended_jobs = list(executor.collected_recommendations.values())[:5]

        # Refresh memory snapshot after any update_preferences tool calls
        refreshed_snapshot = self.memory_service.build_memory_snapshot(db, candidate_id)

        self.memory_service.append_message(
            db=db,
            conversation_id=conv.id,
            role="assistant",
            content=structured.agent_message,
            intent=structured.intent,
            tool_calls=[t.model_dump() for t in executor.execution_records],
            recommendations=[r.model_dump() for r in structured.recommended_jobs],
            follow_up_suggestion=structured.follow_up_suggestion,
            fallback_used=fallback_used,
        )

        return AgentChatResponse(
            conversation_id=conv.id,
            candidate_id=candidate_id,
            intent=structured.intent,
            agent_message=structured.agent_message,
            recommended_jobs=structured.recommended_jobs,
            follow_up_suggestion=structured.follow_up_suggestion,
            tool_executions=executor.execution_records,
            fallback_used=fallback_used,
            active_preferences_snapshot=refreshed_snapshot.get("persistent_preferences", {}),
        )

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=1, max=3), reraise=True)
    def _generate_with_retry(self, client: Any, model: str, contents: Any, config: Any) -> Any:
        return client.models.generate_content(model=model, contents=contents, config=config)

    def _run_gemini_agent(
        self,
        cleaned_msg: str,
        memory_snapshot: dict[str, Any],
        prior_messages: list[Any],
        executor: AgentToolExecutor,
    ) -> AgentStructuredOutput:
        from google import genai
        from google.genai import types

        settings = get_settings()
        client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=settings.LLM_TIMEOUT_SECONDS * 1000),
        )
        tools = build_gemini_tools()

        history_lines = []
        for m in prior_messages:
            history_lines.append(f"{m.role.upper()}: {m.content[:500]}")
        history_block = "\n".join(history_lines) if history_lines else "No prior messages in this thread."

        initial_prompt = (
            f"Candidate Profile & Persistent Memory (from PostgreSQL):\n{memory_snapshot}\n\n"
            f"Recent Conversation History:\n{history_block}\n\n"
            f"Current User Message:\n{cleaned_msg}"
        )

        contents: list[types.Content] = [
            types.Content(role="user", parts=[types.Part.from_text(text=initial_prompt)])
        ]

        last_text = ""
        for _ in range(MAX_TOOL_ITERATIONS):
            response = self._generate_with_retry(
                client=client,
                model=settings.GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=CAREER_AGENT_SYSTEM_PROMPT,
                    tools=tools,
                    temperature=0.2,
                ),
            )

            candidate_content = response.candidates[0].content if response.candidates else None
            if candidate_content is not None:
                contents.append(candidate_content)

            function_calls = getattr(response, "function_calls", None) or []
            if not function_calls:
                last_text = getattr(response, "text", "") or ""
                break

            response_parts: list[types.Part] = []
            for fc in function_calls:
                fc_name = fc.name
                fc_args = dict(fc.args) if fc.args else {}
                tool_result = executor.execute(fc_name, fc_args)
                response_parts.append(
                    types.Part.from_function_response(
                        name=fc_name,
                        response={"result": tool_result},
                    )
                )
            contents.append(types.Content(role="tool", parts=response_parts))

        # Final structured synthesis pass strictly grounded in tool outputs
        synthesis_prompt = (
            "Synthesize the final structured JSON response based ONLY on the conversation and tool outputs above.\n"
            f"Draft response text: {last_text}\n"
            f"Collected real job records from tools: {[r.model_dump() for r in executor.collected_recommendations.values()]}"
        )
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=synthesis_prompt)]))

        structured_resp = self._generate_with_retry(
            client=client,
            model=settings.GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=CAREER_AGENT_SYSTEM_PROMPT,
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=AgentStructuredOutput,
            ),
        )
        if structured_resp.parsed is not None:
            if isinstance(structured_resp.parsed, AgentStructuredOutput):
                return structured_resp.parsed
            return AgentStructuredOutput.model_validate(structured_resp.parsed)
        return AgentStructuredOutput.model_validate_json(structured_resp.text)

    def _run_fallback_agent(
        self,
        cleaned_msg: str,
        memory_snapshot: dict[str, Any],
        executor: AgentToolExecutor,
    ) -> AgentStructuredOutput:
        """Deterministic tool-executing fallback when Gemini API is not configured or unavailable."""
        low = cleaned_msg.lower()
        prefs = memory_snapshot.get("persistent_preferences", {})

        # 1. Detect explicit preference updates and persist via update_preferences tool
        pref_updates_made: list[str] = []
        if "prefer" in low or "looking for" in low or "interested in" in low or "want" in low or "exclude" in low:
            if "remote" in low and "hybrid" not in low:
                executor.execute(
                    "update_preferences",
                    {"preference_field": "work_mode_preference", "new_value": "remote"},
                )
                pref_updates_made.append("work mode = remote")
            elif "hybrid" in low:
                executor.execute(
                    "update_preferences",
                    {"preference_field": "work_mode_preference", "new_value": "hybrid"},
                )
                pref_updates_made.append("work mode = hybrid")

            if "intern" in low:
                existing_emp = list(prefs.get("employment_types") or [])
                if "internship" not in [e.lower() for e in existing_emp]:
                    existing_emp.append("internship")
                    executor.execute(
                        "update_preferences",
                        {"preference_field": "employment_types", "new_value": existing_emp},
                    )
                    pref_updates_made.append("employment type = internship")

            matched_cities = [city for city in KNOWN_CITIES if city.lower() in low]
            if matched_cities:
                merged_locs = list(dict.fromkeys(list(prefs.get("preferred_locations") or []) + matched_cities))
                executor.execute(
                    "update_preferences",
                    {"preference_field": "preferred_locations", "new_value": merged_locs},
                )
                pref_updates_made.append(f"locations = {', '.join(merged_locs)}")

            matched_interests = [
                term for term in KNOWN_INTEREST_TERMS
                if re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", low)
            ]
            if matched_interests:
                merged_interests = list(
                    dict.fromkeys(list(prefs.get("career_interests") or []) + matched_interests)
                )
                executor.execute(
                    "update_preferences",
                    {"preference_field": "career_interests", "new_value": merged_interests},
                )
                pref_updates_made.append(f"interests = {', '.join(merged_interests)}")

        # 2. Check for save_job / explain_match / get_job_details requests referencing an ID
        uuid_match = UUID_RE.search(cleaned_msg)
        if uuid_match and "save" in low:
            res = executor.execute("save_job", {"job_id": uuid_match.group(0)})
            return AgentStructuredOutput(
                intent="save_job",
                agent_message=(
                    f"Saved **{res.get('title', 'the selected job')}** at {res.get('company', '')} "
                    "to your shortlist (fallback deterministic mode)."
                    if res.get("status") in {"saved", "already_saved"}
                    else f"Could not save job: {res.get('error', 'not found')}"
                ),
                recommended_jobs=[],
                follow_up_suggestion="View your shortlist on the Saved Jobs page or ask for more recommendations.",
            )

        if uuid_match and ("explain" in low or "why" in low or "gap" in low):
            res = executor.execute("explain_match", {"job_id": uuid_match.group(0)})
            if res.get("status") == "success":
                return AgentStructuredOutput(
                    intent="skill_gap_analysis",
                    agent_message=(
                        f"**{res['title']}** at **{res['company']}** scores **{res['match_score']}/100** "
                        f"(heuristic relevance score).\n\n"
                        f"- **Why it fits:** {res['why_suitable']}\n"
                        f"- **Skill gaps:** {res['potential_gaps']}"
                    ),
                    recommended_jobs=[],
                    follow_up_suggestion="Ask me to save this job or search for similar roles.",
                )

        # 3. Default / Recommendation / Search flow using real backend tools
        rec_args: dict[str, Any] = {"query": cleaned_msg, "limit": 5}
        if "remote" in low:
            rec_args["work_mode"] = "remote"
        if "intern" in low:
            rec_args["employment_type"] = "internship"

        rec_res = executor.execute("recommend_jobs", rec_args)
        recs = list(executor.collected_recommendations.values())[:5]

        # If user specifically asked about missing skills across matches
        if "missing" in low or "gap" in low or "improve" in low:
            all_missing: list[str] = []
            for r in recs:
                for sk in r.missing_skills:
                    if sk not in all_missing:
                        all_missing.append(sk)
            gap_text = (
                f"Across your top {len(recs)} matched roles, the most common missing required skills are: "
                f"**{', '.join(all_missing[:8])}**."
                if all_missing
                else "Your profile covers all listed required skills for the top matched roles."
            )
            return AgentStructuredOutput(
                intent="skill_gap_analysis",
                agent_message=(
                    f"[Fallback Mode — Gemini API key not configured]\n\n{gap_text}"
                ),
                recommended_jobs=recs,
                follow_up_suggestion="Update your profile skills if you already have experience with any of these, or ask for roles focusing on a specific skill.",
            )

        pref_note = (
            f"Saved your updated preferences ({'; '.join(pref_updates_made)}). "
            if pref_updates_made
            else ""
        )
        if recs:
            top = recs[0]
            msg = (
                f"[Fallback Mode — Gemini API key not configured]\n\n"
                f"{pref_note}I retrieved and ranked **{len(recs)} personalized opportunities** "
                f"using your stored profile, persistent preferences, and hybrid semantic search. "
                f"Top match: **{top.title}** at **{top.company}** ({top.match_score}/100 heuristic relevance)."
            )
        else:
            msg = (
                f"[Fallback Mode — Gemini API key not configured]\n\n"
                f"{pref_note}No jobs matched the strict combination of filters. "
                "Try broadening your location or work mode preferences."
            )

        return AgentStructuredOutput(
            intent="preference_update" if pref_updates_made else "job_recommendation",
            agent_message=msg,
            recommended_jobs=recs,
            follow_up_suggestion="Ask me what skills you are missing for these roles, or tell me to save a specific job.",
        )
