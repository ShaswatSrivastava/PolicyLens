"""AI Assistant chat Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ChatCitation(BaseModel):
    scheme_id: Optional[str] = None
    scheme_name: Optional[str] = None
    document_name: str
    source_url: str
    page_number: Optional[int] = None
    last_verified_at: Optional[str] = None
    snippet: str


class FollowUpOption(BaseModel):
    label: str
    label_hi: str = ""
    value: Any


class FollowUpQuestion(BaseModel):
    id: str
    scheme_id: str
    field: str
    question: str
    question_hi: str = ""
    options: List[FollowUpOption] = []


class ConditionEvidence(BaseModel):
    condition: str
    document_name: str
    page_number: int = 1
    source_url: str = ""
    quoted_passage: str = ""


class ChatSchemeCard(BaseModel):
    id: str
    name: str
    name_hi: str
    category: str
    intent_sector: Optional[str] = None
    benefits: str
    official_url: str
    eligibility_status: Optional[str] = None
    recommended_action: Optional[str] = None
    verification_portal: Optional[str] = None
    missing_count: int = 0
    missing_information: List[str] = []
    evidence: List[ChatCitation] = []
    condition_evidence: List[ConditionEvidence] = []


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(default=None, max_length=64)
    language: Optional[str] = Field(default=None, pattern="^(en|hi|bn|te|mr|ta|gu|kn|ml|pa|or|as|ur)$")
    profile_override: Optional[Dict[str, Any]] = None


class LiveGovResult(BaseModel):
    title: str
    official_url: str
    domain: str
    snippet: str
    raw_text_for_ingest: str = ""
    verified_domain: bool = True


class ChatResponse(BaseModel):
    conversation_id: str
    language: str
    intent: str
    reply: str
    scheme_cards: List[ChatSchemeCard] = []
    citations: List[ChatCitation] = []
    eligibility_results: List[Dict[str, Any]] = []
    categorized_recommendations: Dict[str, List[Dict[str, Any]]] = {}
    other_opportunities: List[Dict[str, Any]] = []
    followup_questions: List[FollowUpQuestion] = []
    live_gov_results: List[LiveGovResult] = []
    ai_mode: str  # "gemini_rag" | "deterministic_rag_fallback"
    gemini_configured: bool = False
    created_at: datetime


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: str
    role: str
    message: str
    metadata_json: Optional[Dict[str, Any]] = None
    created_at: datetime


class ChatConversationSummary(BaseModel):
    conversation_id: str
    title: str
    last_message_at: datetime
    message_count: int
