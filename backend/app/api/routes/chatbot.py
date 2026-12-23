"""AI Assistant conversational endpoints powered by LangGraph, ChromaDB RAG, and Gemini."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai.langgraph_workflow import PolicyLensWorkflow
from app.api.deps import get_current_user_optional
from app.database.connection import get_db
from app.models.chat import ChatHistory
from app.models.user import User
from app.core.config import get_settings
from app.schemas.chat import (
    ChatCitation,
    ChatConversationSummary,
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    ChatSchemeCard,
    FollowUpQuestion,
    LiveGovResult,
)
from app.services.profile_service import profile_to_dict

router = APIRouter(prefix="/chat", tags=["AI Assistant"])


def _run_chat_turn(
    payload: ChatRequest,
    current_user: Optional[User],
    db: Session,
) -> ChatResponse:
    conv_id = payload.conversation_id or f"conv_{uuid.uuid4().hex[:12]}"

    # Load recent conversation history for context
    history_rows = (
        db.query(ChatHistory)
        .filter(ChatHistory.conversation_id == conv_id)
        .order_by(ChatHistory.created_at.asc())
        .limit(12)
        .all()
    )
    history = [{"role": r.role, "message": r.message} for r in history_rows]

    user_profile: Dict[str, Any] = {}
    for row in history_rows:
        if row.role == "assistant" and isinstance(row.metadata_json, dict):
            prev_profile = row.metadata_json.get("merged_profile")
            if isinstance(prev_profile, dict):
                user_profile.update({k: v for k, v in prev_profile.items() if v is not None})
    if current_user and current_user.profile:
        for k, v in profile_to_dict(current_user.profile).items():
            if v is not None:
                user_profile.setdefault(k, v)
    if payload.profile_override:
        user_profile.update(payload.profile_override)

    workflow = PolicyLensWorkflow(db=db)
    final_state = workflow.run(
        query=payload.message,
        explicit_language=payload.language,
        user_profile=user_profile,
        chat_history=history,
    )

    now = datetime.now(timezone.utc)
    reply_text = final_state.get("final_reply", "")
    lang = final_state.get("language", "en")
    intent = final_state.get("intent", "scheme_discovery")
    ai_mode = final_state.get("ai_mode", "deterministic_rag_fallback")
    gemini_configured = bool(final_state.get("gemini_configured", get_settings().gemini_configured))
    citations = [ChatCitation(**c) for c in (final_state.get("citations") or [])]
    scheme_cards = [ChatSchemeCard(**c) for c in (final_state.get("scheme_cards") or [])]
    elig_results = final_state.get("eligibility_results") or []
    categorized = final_state.get("categorized_recommendations") or {}
    other_opps = final_state.get("other_opportunities") or []
    followup_questions = [FollowUpQuestion(**q) for q in (final_state.get("followup_questions") or [])]
    live_gov_results = [LiveGovResult(**g) for g in (final_state.get("live_gov_results") or [])]
    merged_profile = final_state.get("merged_profile") or user_profile

    # Persist user message and assistant reply
    user_id = current_user.id if current_user else None
    db.add(
        ChatHistory(
            user_id=user_id,
            conversation_id=conv_id,
            role="user",
            message=payload.message,
            metadata_json={"language": lang},
            created_at=now,
        )
    )
    db.add(
        ChatHistory(
            user_id=user_id,
            conversation_id=conv_id,
            role="assistant",
            message=reply_text,
            metadata_json={
                "language": lang,
                "intent": intent,
                "ai_mode": ai_mode,
                "gemini_configured": gemini_configured,
                "merged_profile": merged_profile,
                "citations": [c.model_dump() for c in citations],
                "scheme_cards": [c.model_dump() for c in scheme_cards],
                "eligibility_results": elig_results,
                "categorized_recommendations": categorized,
                "other_opportunities": other_opps,
                "followup_questions": [q.model_dump() for q in followup_questions],
                "live_gov_results": [g.model_dump() for g in live_gov_results],
            },
            created_at=now,
        )
    )
    db.commit()

    return ChatResponse(
        conversation_id=conv_id,
        language=lang,
        intent=intent,
        reply=reply_text,
        scheme_cards=scheme_cards,
        citations=citations,
        eligibility_results=elig_results,
        categorized_recommendations=categorized,
        other_opportunities=other_opps,
        followup_questions=followup_questions,
        live_gov_results=live_gov_results,
        ai_mode=ai_mode,
        gemini_configured=gemini_configured,
        created_at=now,
    )


@router.post("", response_model=ChatResponse)
def chat_with_assistant(
    payload: ChatRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Process a bilingual citizen query through the LangGraph RAG + Eligibility workflow."""
    return _run_chat_turn(payload, current_user, db)


@router.post("/stream")
def chat_stream(
    payload: ChatRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Stream assistant response as Server-Sent Events (SSE) followed by structured metadata."""
    response = _run_chat_turn(payload, current_user, db)

    def event_generator():
        words = response.reply.split(" ")
        chunk_size = 6
        for idx in range(0, len(words), chunk_size):
            piece = " ".join(words[idx : idx + chunk_size])
            if idx + chunk_size < len(words):
                piece += " "
            yield f"data: {json.dumps({'type': 'token', 'content': piece})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'payload': response.model_dump(mode='json')})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/history")
def get_chat_history(
    conversation_id: Optional[str] = Query(default=None),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Retrieve messages for a specific conversation or list recent conversations for the user."""
    if conversation_id:
        q = db.query(ChatHistory).filter(ChatHistory.conversation_id == conversation_id)
        if current_user:
            q = q.filter((ChatHistory.user_id == current_user.id) | (ChatHistory.user_id.is_(None)))
        else:
            q = q.filter(ChatHistory.user_id.is_(None))
        rows = q.order_by(ChatHistory.created_at.asc()).all()
        return {"conversation_id": conversation_id, "messages": [ChatMessageOut.model_validate(r) for r in rows]}

    if not current_user:
        return {"conversations": []}

    conv_rows = (
        db.query(
            ChatHistory.conversation_id,
            func.max(ChatHistory.created_at).label("last_at"),
            func.count(ChatHistory.id).label("msg_count"),
        )
        .filter(ChatHistory.user_id == current_user.id)
        .group_by(ChatHistory.conversation_id)
        .order_by(func.max(ChatHistory.created_at).desc())
        .limit(20)
        .all()
    )
    summaries: List[ChatConversationSummary] = []
    for cid, last_at, msg_count in conv_rows:
        first_user_msg = (
            db.query(ChatHistory)
            .filter(
                ChatHistory.user_id == current_user.id,
                ChatHistory.conversation_id == cid,
                ChatHistory.role == "user",
            )
            .order_by(ChatHistory.created_at.asc())
            .first()
        )
        title = (
            (first_user_msg.message[:64] + "...")
            if first_user_msg and len(first_user_msg.message) > 64
            else (first_user_msg.message if first_user_msg else "Conversation")
        )
        summaries.append(
            ChatConversationSummary(
                conversation_id=cid,
                title=title,
                last_message_at=last_at,
                message_count=msg_count,
            )
        )
    return {"conversations": summaries}
