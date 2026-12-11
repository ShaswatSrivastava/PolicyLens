"""LangGraph multi-node workflow for PolicyLens AI Assistant.

Flow:
  detect_language -> classify_intent -> extract_profile -> retrieve_schemes
    --[if eligibility/profile present]--> evaluate_eligibility -> retrieve_documents
    --[else]--> retrieve_documents
  -> generate_explanation -> validate_response -> finalize_response
"""

import re
from typing import Any, Dict, List, Optional

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.ai.state import AgentState
from app.models.scheme import Scheme
from app.services.eligibility_engine import EligibilityEngine
from app.services.gemini_service import GeminiService
from app.services.gov_search_service import GovSearchService
from app.services.rag_service import RAGService
from app.services.translation_service import TranslationService

HINGLISH_MARKERS = {
    "kya",
    "kaun",
    "kon",
    "meri",
    "mera",
    "mujhe",
    "hain",
    "hai",
    "ke",
    "liye",
    "yojana",
    "patra",
    "kisan",
    "batao",
    "chahiye",
    "aay",
    "lakh",
    "kitni",
    "kaise",
    "hoon",
    "hu",
    "kagaz",
    "dastavez",
}

SCHEME_KEYWORD_MAP: Dict[str, List[str]] = {
    "PM_KISAN": ["pm-kisan", "pm kisan", "kisan", "किसान", "farmer", "farmers", "agriculture", "farming"],
    "PM_JAY": ["pm-jay", "pmjay", "ayushman", "आयुष्मान", "health", "hospital", "insurance", "medical", "swasthya"],
    "PMAY_U_2": ["pmay", "awas", "आवास", "house", "housing", "home", "makan", "मकान"],
    "PM_USP_CSSS": ["nsp", "scholarship", "छात्रवृत्ति", "student", "students", "college", "university", "छात्र"],
    "SUKANYA_SAMRIDDHI": ["sukanya", "samriddhi", "ssy", "सुकन्या", "girl child", "daughter", "beti", "बेटी"],
    "ATAL_PENSION": ["atal pension", "apy", "अटल पेंशन", "pension", "पेंशन", "retirement"],
    "PM_SVANIDHI": ["svanidhi", "स्वनिधि", "street vendor", "vendor", "hawker", "रेहड़ी", "पटरी", "thela"],
}


class PolicyLensWorkflow:
    """Compiles and executes the PolicyLens LangGraph StateGraph."""

    def __init__(
        self,
        db: Session,
        rag_service: Optional[RAGService] = None,
        gemini_service: Optional[GeminiService] = None,
        gov_search_service: Optional[GovSearchService] = None,
    ):
        self.db = db
        self.rag_service = rag_service or RAGService()
        self.gemini_service = gemini_service or GeminiService()
        self.gov_search = gov_search_service or GovSearchService()
        self.engine = EligibilityEngine()
        self.graph = self._compile_graph()

    def _compile_graph(self):
        builder = StateGraph(AgentState)

        builder.add_node("detect_language", self.detect_language)
        builder.add_node("classify_intent", self.classify_intent)
        builder.add_node("extract_profile", self.extract_profile)
        builder.add_node("retrieve_schemes", self.retrieve_schemes)
        builder.add_node("evaluate_eligibility", self.evaluate_eligibility)
        builder.add_node("live_gov_fallback", self.live_gov_fallback)
        builder.add_node("retrieve_documents", self.retrieve_documents)
        builder.add_node("generate_explanation", self.generate_explanation)
        builder.add_node("validate_response", self.validate_response)
        builder.add_node("finalize_response", self.finalize_response)

        builder.add_edge(START, "detect_language")
        builder.add_edge("detect_language", "classify_intent")
        builder.add_edge("classify_intent", "extract_profile")
        builder.add_edge("extract_profile", "retrieve_schemes")
        builder.add_conditional_edges(
            "retrieve_schemes",
            self.route_after_schemes,
            {
                "evaluate_eligibility": "evaluate_eligibility",
                "live_gov_fallback": "live_gov_fallback",
                "retrieve_documents": "retrieve_documents",
            },
        )
        builder.add_edge("evaluate_eligibility", "retrieve_documents")
        builder.add_edge("live_gov_fallback", "retrieve_documents")
        builder.add_edge("retrieve_documents", "generate_explanation")
        builder.add_edge("generate_explanation", "validate_response")
        builder.add_edge("validate_response", "finalize_response")
        builder.add_edge("finalize_response", END)

        return builder.compile()

    def detect_language(self, state: AgentState) -> Dict[str, Any]:
        """Detect Hindi (Devanagari/Hinglish) vs English, honoring any supported language code."""
        from app.services.translation_service import SUPPORTED_LANGUAGES

        explicit = state.get("explicit_language")
        if explicit and explicit in SUPPORTED_LANGUAGES:
            return {"language": explicit}

        query = state.get("query", "")
        if re.search(r"[\u0900-\u097F]", query):
            return {"language": "hi"}

        tokens = set(re.findall(r"[a-zA-Z]+", query.lower()))
        if len(tokens.intersection(HINGLISH_MARKERS)) >= 2:
            return {"language": "hi"}

        return {"language": "en"}

    def classify_intent(self, state: AgentState) -> Dict[str, Any]:
        """Classify user intent for downstream routing."""
        q = state.get("query", "").lower()
        doc_terms = ["document", "documents", "required", "kagaz", "dastavez", "दस्तावेज़", "कागज़", "certificate"]
        elig_terms = [
            "eligible",
            "eligibility",
            "qualify",
            "patra",
            "पात्र",
            "income",
            "lakh",
            "लाख",
            "age",
            "sal",
            "saal",
            "वर्ष",
            "can i apply",
            "mil sakti",
            "milegi",
        ]
        apply_terms = ["apply", "how to", "process", "procedure", "आवेदन", "कैसे"]

        if any(term in q for term in elig_terms):
            intent = "eligibility_check"
        elif any(term in q for term in doc_terms):
            intent = "document_inquiry"
        elif any(term in q for term in apply_terms):
            intent = "application_guidance"
        else:
            intent = "scheme_discovery"
        return {"intent": intent}

    def extract_profile(self, state: AgentState) -> Dict[str, Any]:
        """Extract structured demographic/income signals from natural language and merge with profile."""
        q = state.get("query", "").lower()
        extracted: Dict[str, Any] = {}

        # Income extraction (supports '2 lakh', '2.5 lakhs', '₹3,00,000', '200000')
        lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|लाख)", q)
        if lakh_match:
            extracted["annual_income"] = float(lakh_match.group(1)) * 100000.0
        else:
            rupee_match = re.search(r"(?:rs\.?|₹|inr)\s*([\d,]{4,9})", q)
            if rupee_match:
                extracted["annual_income"] = float(rupee_match.group(1).replace(",", ""))

        # Age extraction
        age_match = re.search(r"(?:age(?:\s+is)?|aged|umar|उम्र)\s*[:=]?\s*(\d{1,2})\b|\b(\d{1,2})\s*(?:years old|yrs|saal|वर्ष)", q)
        if age_match:
            age_val = int(age_match.group(1) or age_match.group(2))
            if 0 <= age_val <= 110:
                extracted["age"] = age_val

        # Occupation hints
        if any(w in q for w in ["farmer", "kisan", "किसान", "agriculture", "farming"]):
            extracted["occupation"] = "farmer"
        elif any(w in q for w in ["student", "छात्र", "college", "university", "scholarship"]):
            extracted["occupation"] = "student"
            extracted["is_enrolled_fulltime_degree"] = True
        elif any(w in q for w in ["street vendor", "vendor", "hawker", "रेहड़ी", "svanidhi"]):
            extracted["occupation"] = "street_vendor"
            extracted["is_street_vendor"] = True

        # Urban / rural hints
        if any(w in q for w in ["urban", "city", "town", "शहर", "शहरी"]):
            extracted["urban_or_rural"] = "urban"
        elif any(w in q for w in ["rural", "village", "gaon", "ग्रामीण", "गांव"]):
            extracted["urban_or_rural"] = "rural"

        # Girl child hint
        if any(w in q for w in ["girl child", "daughter", "beti", "बेटी", "sukanya"]):
            extracted["has_girl_child_under_10"] = True

        base_profile = dict(state.get("user_profile") or {})
        merged = {**base_profile, **extracted}
        return {"extracted_profile": extracted, "merged_profile": merged}

    def retrieve_schemes(self, state: AgentState) -> Dict[str, Any]:
        """Find candidate government schemes matching query keywords, full catalog, or extracted profile."""
        q = state.get("query", "").lower()
        all_schemes = self.db.query(Scheme).filter(Scheme.status == "active").all()
        matched_ids = set()

        for scheme_id, keywords in SCHEME_KEYWORD_MAP.items():
            if any(kw in q for kw in keywords):
                matched_ids.add(scheme_id)

        stopwords = {
            "what", "which", "when", "where", "how", "tell", "about", "explain", "scheme",
            "schemes", "yojana", "government", "govt", "india", "indian", "please", "give",
            "show", "details", "information", "info", "check", "eligible", "eligibility",
            "required", "documents", "document", "apply", "batao", "mujhe", "meri", "mera",
            "kya", "kaun", "hain", "hai", "ke", "liye", "patra", "for", "the", "and", "are",
            "available", "under", "pradhan", "mantri", "mukhyamantri",
        }
        hindi_synonyms = {
            "किसान": ["farmer", "kisan", "agriculture"],
            "स्वास्थ्य": ["health", "ayushman", "hospital"],
            "छात्र": ["student", "scholarship", "education"],
            "छात्रवृत्ति": ["scholarship", "student", "education"],
            "आवास": ["housing", "awas", "pmay"],
            "मकान": ["housing", "awas", "pmay"],
            "महिला": ["women", "mahila", "ladli", "beti", "matru"],
            "बेटी": ["girl", "sukanya", "beti", "ladli"],
            "पेंशन": ["pension", "atal", "old age", "maandhan"],
            "कौशल": ["skill", "kaushal", "training", "pmkvy"],
            "मुद्रा": ["mudra", "business", "loan"],
            "स्वनिधि": ["svanidhi", "vendor"],
            "उज्ज्वला": ["ujjwala", "lpg", "gas"],
        }

        raw_tokens = re.findall(r"[a-zA-Z0-9\u0900-\u097F]+", q)
        expanded_tokens: List[str] = []
        for tok in raw_tokens:
            if tok in hindi_synonyms:
                expanded_tokens.extend(hindi_synonyms[tok])
            elif len(tok) > 2 and tok not in stopwords:
                expanded_tokens.append(tok)

        local_match_found = True
        if matched_ids:
            selected = [s for s in all_schemes if s.id in matched_ids]
        else:
            min_hits = max(1, (len(expanded_tokens) * 2 + 2) // 3) if len(expanded_tokens) >= 3 else 1
            scored: List[tuple[int, Scheme]] = []
            for s in all_schemes:
                haystack = (
                    f"{s.id} {s.name} {s.name_hi} {s.state_name} {s.category} "
                    f"{s.short_description} {s.target_beneficiaries}"
                ).lower()
                score = sum(1 for tok in expanded_tokens if tok in haystack)
                if score >= min_hits:
                    scored.append((score, s))
            if scored:
                scored.sort(key=lambda pair: (-pair[0], not pair[1].is_featured, pair[1].name))
                selected = [pair[1] for pair in scored[:8]]
            elif state.get("intent") == "eligibility_check" or state.get("extracted_profile"):
                selected = all_schemes
            else:
                selected = []
                local_match_found = False

        scheme_dicts: List[Dict[str, Any]] = []
        lang = state.get("language", "en")
        translator = TranslationService()
        for s in selected:
            loc_name = s.name
            loc_benefits = s.benefits
            loc_elig = s.eligibility_summary
            if lang not in ("en", "hi"):
                loc = translator.get_localized_scheme(self.db, s, lang)
                loc_name = loc["name"]
                loc_benefits = loc["benefits"]
                loc_elig = loc["eligibility_summary"]
            scheme_dicts.append(
                {
                    "id": s.id,
                    "name": loc_name,
                    "name_hi": s.name_hi,
                    "category": s.category,
                    "benefits": loc_benefits,
                    "benefits_hi": s.benefits_hi,
                    "eligibility_summary": loc_elig,
                    "eligibility_summary_hi": s.eligibility_summary_hi,
                    "official_url": s.official_url,
                    "rule_definition": s.eligibility_rule.rule_definition if s.eligibility_rule else None,
                }
            )
        return {
            "matched_schemes": scheme_dicts,
            "local_match_found": local_match_found,
            "live_gov_results": [],
            "live_search_mode": "",
            "live_search_summary": "",
        }

    def route_after_schemes(self, state: AgentState) -> str:
        """Conditional edge deciding eligibility evaluation, live .gov.in fallback, or local RAG."""
        intent = state.get("intent", "")
        merged = state.get("merged_profile") or {}
        meaningful_keys = [k for k, v in merged.items() if v is not None and v != ""]
        if intent == "eligibility_check" or (meaningful_keys and state.get("extracted_profile")):
            return "evaluate_eligibility"
        if not state.get("local_match_found", True):
            return "live_gov_fallback"
        return "retrieve_documents"

    def live_gov_fallback(self, state: AgentState) -> Dict[str, Any]:
        """Search official .gov.in / .nic.in portals when query is absent from local SQL/RAG."""
        res = self.gov_search.search_official_sources(state.get("query", ""), max_results=4)
        return {
            "live_gov_results": res.get("results", []),
            "live_search_mode": res.get("search_mode", "official_portal_referral"),
            "live_search_summary": res.get("summary_text") or res.get("note", ""),
        }

    def evaluate_eligibility(self, state: AgentState) -> Dict[str, Any]:
        """Run deterministic rule-based EligibilityEngine on matched schemes."""
        language = state.get("language", "en")
        profile = state.get("merged_profile") or {}
        results: List[Dict[str, Any]] = []

        for s in state.get("matched_schemes") or []:
            rule_def = s.get("rule_definition")
            if not rule_def:
                continue
            res = self.engine.evaluate_scheme(
                scheme_id=s["id"],
                scheme_name=s["name"],
                scheme_name_hi=s["name_hi"],
                rule_definition=rule_def,
                profile=profile,
                language=language,
            )
            results.append(
                {
                    "scheme_id": res.scheme_id,
                    "scheme_name": res.scheme_name,
                    "scheme_name_hi": res.scheme_name_hi,
                    "status": res.status,
                    "conditions_passed": res.conditions_passed,
                    "conditions_failed": res.conditions_failed,
                    "missing_information": res.missing_information,
                    "exclusions_triggered": res.exclusions_triggered,
                    "explanation": res.explanation,
                    "official_url": s["official_url"],
                }
            )

        # Sort Eligible -> Potentially Eligible -> Not Eligible
        priority = {"ELIGIBLE": 0, "POTENTIALLY_ELIGIBLE": 1, "NOT_ELIGIBLE": 2}
        results.sort(key=lambda r: priority.get(r["status"], 3))
        return {"eligibility_results": results}

    def retrieve_documents(self, state: AgentState) -> Dict[str, Any]:
        """Retrieve relevant official chunks from ChromaDB when matching local schemes."""
        if not state.get("local_match_found", True) and (state.get("live_gov_results") or []):
            return {"retrieved_docs": [], "citations": []}

        query = state.get("query", "")
        matched = state.get("matched_schemes") or []
        scheme_filter = matched[0]["id"] if len(matched) == 1 else None
        docs = self.rag_service.retrieve(query=query, k=5, scheme_id=scheme_filter)
        if not docs and scheme_filter:
            docs = self.rag_service.retrieve(query=query, k=5, scheme_id=None)

        citations: List[Dict[str, Any]] = []
        seen_keys = set()
        for d in docs:
            meta = d.get("metadata", {})
            key = (meta.get("document_name", ""), meta.get("page_number", 1))
            if key in seen_keys:
                continue
            seen_keys.add(key)
            citations.append(
                {
                    "scheme_id": meta.get("scheme_id"),
                    "scheme_name": meta.get("scheme_name"),
                    "document_name": meta.get("document_name", "Verified Scheme Document"),
                    "source_url": meta.get("source_url", ""),
                    "page_number": meta.get("page_number", 1),
                    "last_verified_at": meta.get("last_verified_at"),
                    "snippet": (d.get("text") or "")[:220],
                }
            )
        return {"retrieved_docs": docs, "citations": citations}

    def generate_explanation(self, state: AgentState) -> Dict[str, Any]:
        """Generate grounded response using Gemini, live .gov.in fallback, or deterministic RAG fallback."""
        live_hits = state.get("live_gov_results") or []
        if live_hits and not (state.get("matched_schemes") or []):
            lang = state.get("language", "en")
            query = state.get("query", "")
            lines = [
                f"**Official .gov.in Fallback Search for:** \"{query}\"",
                "",
                "This scheme was not found in the local PolicyLens database yet, so PolicyLens queried official Indian government portals (`.gov.in` / `.nic.in`):",
                "",
            ]
            summary = (state.get("live_search_summary") or "").strip()
            if summary:
                lines.extend([summary, ""])
            for hit in live_hits:
                lines.append(f"- **{hit['title']}** ({hit['domain']}) — [Official Link]({hit['official_url']})")
                if hit.get("snippet"):
                    lines.append(f"  {hit['snippet']}")
            lines.extend(
                [
                    "",
                    "You can click **Save to PolicyLens Database** below any verified result card to ingest its guidelines into SQLite and ChromaDB so eligibility checking works immediately.",
                ]
            )
            reply = "\n".join(lines)
            if lang != "en":
                reply = TranslationService().translate_text(reply, lang)
            mode = state.get("live_search_mode") or "official_portal_referral"
            return {"draft_reply": reply, "ai_mode": mode}

        reply, ai_mode = self.gemini_service.generate_grounded_answer(
            query=state.get("query", ""),
            language=state.get("language", "en"),
            intent=state.get("intent", "scheme_discovery"),
            retrieved_docs=state.get("retrieved_docs") or [],
            scheme_summaries=state.get("matched_schemes") or [],
            eligibility_results=state.get("eligibility_results") or [],
            history=state.get("chat_history") or [],
        )
        return {"draft_reply": reply, "ai_mode": ai_mode}

    def validate_response(self, state: AgentState) -> Dict[str, Any]:
        """Ensure response cites verified status and does not omit preliminary disclaimer."""
        from app.services.translation_service import get_disclaimer

        draft = state.get("draft_reply", "")
        language = state.get("language", "en")
        notes: List[str] = []

        # Append grounded disclaimer if not already included
        if "official" not in draft.lower() and "आधिकारिक" not in draft and "पोर्टल" not in draft:
            draft += f"\n\n*{get_disclaimer(language)}*"
            notes.append("Added official portal verification disclaimer.")

        elig_map = {r["scheme_id"]: r["status"] for r in (state.get("eligibility_results") or [])}
        cards: List[Dict[str, Any]] = []
        for s in (state.get("matched_schemes") or [])[:5]:
            cards.append(
                {
                    "id": s["id"],
                    "name": s["name"],
                    "name_hi": s["name_hi"],
                    "category": s["category"],
                    "benefits": s["benefits"],
                    "official_url": s["official_url"],
                    "eligibility_status": elig_map.get(s["id"]),
                }
            )
        return {"final_reply": draft, "scheme_cards": cards, "validation_notes": notes}

    def finalize_response(self, state: AgentState) -> Dict[str, Any]:
        """Finalize workflow output."""
        return {"final_reply": state.get("final_reply") or state.get("draft_reply", "")}

    def run(
        self,
        query: str,
        explicit_language: Optional[str] = None,
        user_profile: Optional[Dict[str, Any]] = None,
        chat_history: Optional[List[Dict[str, str]]] = None,
    ) -> AgentState:
        """Invoke the compiled LangGraph workflow synchronously."""
        initial_state: AgentState = {
            "query": query,
            "explicit_language": explicit_language,
            "user_profile": user_profile or {},
            "chat_history": chat_history or [],
        }
        return self.graph.invoke(initial_state)
