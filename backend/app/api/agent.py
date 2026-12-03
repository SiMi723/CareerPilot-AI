"""AI career agent chat and conversation history endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agent.agent import CareerAgentService
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.conversation import Conversation, Message
from app.schemas.agent import (
    AgentChatRequest,
    AgentChatResponse,
    ConversationOut,
    MessageOut,
)

router = APIRouter(prefix="/api/v1/agent", tags=["AI Agent"])


@router.post("/chat", response_model=AgentChatResponse)
@limiter.limit("30/minute")
def agent_chat(
    request: Request,
    payload: AgentChatRequest,
    db: Session = Depends(get_db),
) -> AgentChatResponse:
    service = CareerAgentService()
    try:
        return service.chat(
            db=db,
            candidate_id=payload.candidate_id,
            user_message=payload.message,
            conversation_id=payload.conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/candidates/{candidate_id}/conversations", response_model=list[ConversationOut])
def list_candidate_conversations(
    candidate_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    convs = db.scalars(
        select(Conversation)
        .options(joinedload(Conversation.messages))
        .where(Conversation.candidate_id == candidate_id)
        .order_by(Conversation.updated_at.desc())
        .limit(20)
    ).unique().all()
    return [ConversationOut.model_validate(c) for c in convs]


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
def get_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ConversationOut:
    conv = db.scalars(
        select(Conversation)
        .options(joinedload(Conversation.messages))
        .where(Conversation.id == conversation_id)
    ).first()
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return ConversationOut.model_validate(conv)


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def get_conversation_messages(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[MessageOut]:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    msgs = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    ).all()
    return [MessageOut.model_validate(m) for m in msgs]
