"""Typed LangGraph state definition for PolicyLens Assistant workflow."""

from typing import Any, Dict, List, Optional, TypedDict


class AgentState(TypedDict, total=False):
    """State passed across all nodes in the PolicyLens LangGraph workflow."""

    # Inputs
    query: str
    explicit_language: Optional[str]
    user_profile: Dict[str, Any]
    chat_history: List[Dict[str, str]]

    # Intermediate reasoning state
    language: str
    intent: str
    extracted_profile: Dict[str, Any]
    merged_profile: Dict[str, Any]
    matched_schemes: List[Dict[str, Any]]
    other_opportunity_schemes: List[Dict[str, Any]]
    filtered_out_reasons: List[Dict[str, str]]
    local_match_found: bool
    live_gov_results: List[Dict[str, Any]]
    live_search_mode: str
    live_search_summary: str
    eligibility_results: List[Dict[str, Any]]
    other_opportunities: List[Dict[str, Any]]
    categorized_recommendations: Dict[str, List[Dict[str, Any]]]
    missing_fields_by_scheme: Dict[str, List[str]]
    followup_questions: List[Dict[str, Any]]
    retrieved_docs: List[Dict[str, Any]]
    citations: List[Dict[str, Any]]
    scheme_cards: List[Dict[str, Any]]

    # Output
    draft_reply: str
    final_reply: str
    ai_mode: str
    gemini_configured: bool
    validation_notes: List[str]
