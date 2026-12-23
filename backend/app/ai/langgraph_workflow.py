"""LangGraph 7-Node Conversational Eligibility & RAG Workflow for PolicyLens.

Graph Flow:
  START
    -> collect_user_profile
    -> identify_relevant_schemes
      --[unlisted scheme query]--> live_gov_fallback -> retrieve_official_evidence -> generate_explanation -> END
      --[eligibility / profile]--> check_missing_information
           --[critical followups missing]--> ask_followup_question -> evaluate_eligibility -> retrieve_official_evidence -> generate_explanation -> END
           --[enough info]--> evaluate_eligibility -> retrieve_official_evidence -> generate_explanation -> END
      --[general scheme inquiry]--> retrieve_official_evidence -> generate_explanation -> END
"""

import re
from typing import Any, Dict, List, Optional

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.ai.state import AgentState
from app.core.config import get_settings
from app.models.scheme import Scheme
from app.services.eligibility_engine import EligibilityEngine
from app.services.gemini_service import GeminiService
from app.services.gov_search_service import GovSearchService
from app.services.rag_service import RAGService
from app.services.translation_service import TranslationService, get_disclaimer

HINGLISH_MARKERS = {
    "kya", "kaun", "kon", "meri", "mera", "mujhe", "hain", "hai", "ke", "liye",
    "yojana", "patra", "kisan", "batao", "chahiye", "aay", "lakh", "kitni",
    "kaise", "hoon", "hu", "kagaz", "dastavez",
}

INDIAN_STATES_LONGEST_FIRST = [
    "Dadra and Nagar Haveli and Daman and Diu", "Andaman and Nicobar Islands",
    "Jammu and Kashmir", "Arunachal Pradesh", "Himachal Pradesh", "Madhya Pradesh",
    "Uttar Pradesh", "Andhra Pradesh", "West Bengal", "Chhattisgarh",
    "Maharashtra", "Tamil Nadu", "Uttarakhand", "Karnataka", "Jharkhand",
    "Telangana", "Rajasthan", "Meghalaya", "Puducherry", "Chandigarh",
    "Lakshadweep", "Haryana", "Gujarat", "Manipur", "Mizoram", "Nagaland",
    "Tripura", "Odisha", "Punjab", "Kerala", "Sikkim", "Ladakh",
    "Assam", "Bihar", "Delhi", "Goa",
]

SCHEME_KEYWORD_MAP: Dict[str, List[str]] = {
    "PM_KISAN": ["pm-kisan", "pm kisan", "kisan samman", "पीएम-किसान", "पीएम किसान"],
    "PM_JAY": ["pm-jay", "pmjay", "ayushman", "आयुष्मान", "health insurance", "hospitalization"],
    "PMAY_U_2": ["pmay-u", "pmay urban", "urban housing", "shahar awas"],
    "PMAY_GRAMIN": ["pmay-g", "pmayg", "pmay gramin", "rural housing", "awaas+"],
    "PM_USP_CSSS": ["nsp", "pm-usp", "central sector scholarship"],
    "SUKANYA_SAMRIDDHI": ["sukanya", "samriddhi", "ssy", "सुकन्या"],
    "ATAL_PENSION": ["atal pension", "apy", "अटल पेंशन"],
    "PM_SVANIDHI": ["svanidhi", "स्वनिधि", "street vendor", "रेहड़ी"],
}

SCHOLARSHIP_CATEGORY_KEYWORDS = ("scholarship", "student", "education")
GIRL_CHILD_SAVINGS_IDS = {"SUKANYA_SAMRIDDHI", "BETI_BACHAO", "UP_KANYA_SUMANGALA", "DL_LADLI_SCHEME"}
MATERNITY_IDS = {"PMMVY", "JANANI_SURAKSHA"}
URBAN_ONLY_IDS = {"PMAY_U_2", "PM_SVANIDHI"}
RURAL_ONLY_IDS = {"PMAY_GRAMIN", "MGNREGA", "DDU_GKY"}


class PolicyLensWorkflow:
    """Compiles and executes the PolicyLens conversational LangGraph StateGraph."""

    def __init__(
        self,
        db: Session,
        rag_service: Optional[RAGService] = None,
        gemini_service: Optional[GeminiService] = None,
        gov_search_service: Optional[GovSearchService] = None,
    ):
        self.db = db
        self.settings = get_settings()
        self.rag_service = rag_service or RAGService()
        self.gemini_service = gemini_service or GeminiService()
        self.gov_search = gov_search_service or GovSearchService()
        self.engine = EligibilityEngine()
        self.graph = self._compile_graph()

    def _compile_graph(self):
        builder = StateGraph(AgentState)

        builder.add_node("collect_user_profile", self.collect_user_profile)
        builder.add_node("identify_relevant_schemes", self.identify_relevant_schemes)
        builder.add_node("check_missing_information", self.check_missing_information)
        builder.add_node("ask_followup_question", self.ask_followup_question)
        builder.add_node("evaluate_eligibility", self.evaluate_eligibility)
        builder.add_node("live_gov_fallback", self.live_gov_fallback)
        builder.add_node("retrieve_official_evidence", self.retrieve_official_evidence)
        builder.add_node("generate_explanation", self.generate_explanation)

        builder.add_edge(START, "collect_user_profile")
        builder.add_edge("collect_user_profile", "identify_relevant_schemes")
        builder.add_conditional_edges(
            "identify_relevant_schemes",
            self.route_after_relevant_schemes,
            {
                "check_missing_information": "check_missing_information",
                "live_gov_fallback": "live_gov_fallback",
                "retrieve_official_evidence": "retrieve_official_evidence",
            },
        )
        builder.add_conditional_edges(
            "check_missing_information",
            self.route_after_missing_check,
            {
                "ask_followup_question": "ask_followup_question",
                "evaluate_eligibility": "evaluate_eligibility",
            },
        )
        builder.add_edge("ask_followup_question", "evaluate_eligibility")
        builder.add_edge("evaluate_eligibility", "retrieve_official_evidence")
        builder.add_edge("live_gov_fallback", "retrieve_official_evidence")
        builder.add_edge("retrieve_official_evidence", "generate_explanation")
        builder.add_edge("generate_explanation", END)

        return builder.compile()

    def collect_user_profile(self, state: AgentState) -> Dict[str, Any]:
        """Node 1: Detect language, classify intent, and extract structured citizen attributes."""
        from app.services.translation_service import SUPPORTED_LANGUAGES

        query = state.get("query", "")
        q = query.lower()

        explicit = state.get("explicit_language")
        if explicit and explicit in SUPPORTED_LANGUAGES:
            language = explicit
        elif re.search(r"[\u0900-\u097F]", query):
            language = "hi"
        elif len(set(re.findall(r"[a-zA-Z]+", q)).intersection(HINGLISH_MARKERS)) >= 2:
            language = "hi"
        else:
            language = "en"

        doc_terms = ["document", "documents", "required", "kagaz", "dastavez", "दस्तावेज़", "कागज़", "certificate"]
        elig_terms = [
            "eligible", "eligibility", "qualify", "patra", "पात्र", "income", "lakh", "लाख",
            "age", "sal", "saal", "वर्ष", "can i apply", "which government schemes can i",
            "mil sakti", "milegi", "land", "acres", "acre", "rural", "urban",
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

        extracted: Dict[str, Any] = {}

        # Income extraction
        lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|लाख)", q)
        if lakh_match:
            extracted["annual_income"] = float(lakh_match.group(1)) * 100000.0
        else:
            rupee_match = re.search(r"(?:rs\.?|₹|inr)\s*([\d,]{4,9})", q)
            if rupee_match:
                extracted["annual_income"] = float(rupee_match.group(1).replace(",", ""))

        # Age extraction
        age_match = re.search(
            r"(?:age(?:\s+is)?|aged|umar|उम्र)\s*[:=]?\s*(\d{1,2})\b|\b(\d{1,2})\s*(?:years old|yrs|saal|वर्ष)",
            q,
        )
        if age_match:
            age_val = int(age_match.group(1) or age_match.group(2))
            if 0 <= age_val <= 110:
                extracted["age"] = age_val

        # Occupation hints
        if any(w in q for w in ["farmer", "kisan", "किसान", "agriculture", "farming", "cultivator"]):
            extracted["occupation"] = "farmer"
        elif any(w in q for w in ["student", "छात्र", "college", "university", "scholarship", "padhai", "degree"]):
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

        # Land ownership extraction (supports "no agricultural land" vs "own 2 acres of land")
        if any(neg in q for neg in ["no agricultural land", "no land", "landless", "don't own land", "without land", "भूमिहीन"]):
            extracted["land_ownership"] = False
        elif any(w in q for w in ["acre", "acres", "hectare", "bigha", "own land", "landowner", "zameen", "जमीन", "एकड़"]):
            extracted["land_ownership"] = True
            if "occupation" not in extracted:
                extracted["occupation"] = "farmer"

        # Housing hints
        if any(neg in q for neg in ["no permanent house", "no pucca house", "kachcha house", "houseless", "homeless", "without a house", "कच्चा मकान", "बेघर"]):
            extracted["owns_pucca_house"] = False
        elif any(pos in q for pos in ["own pucca house", "have a pucca house", "already own a house"]):
            extracted["owns_pucca_house"] = True

        # Girl child / savings hints
        if any(w in q for w in ["girl child", "daughter", "beti", "बेटी", "sukanya"]):
            extracted["has_girl_child_under_10"] = True
            if any(s in q for s in ["save", "saving", "savings", "invest", "sukanya", "deposit", "future"]):
                extracted["girl_child_savings_intent"] = True

        # State extraction
        for st in INDIAN_STATES_LONGEST_FIRST:
            if re.search(rf"\b{re.escape(st.lower())}\b", q):
                extracted["state"] = st
                break

        base_profile = dict(state.get("user_profile") or {})
        merged = {**base_profile, **extracted}

        # Map interactive follow-up family exclusion composite answer cleanly
        if merged.get("family_exclusion_applies") is False:
            merged.setdefault("is_income_tax_payer", False)
            merged.setdefault("is_govt_employee", False)
            merged.setdefault("monthly_pension", 0)
        elif merged.get("family_exclusion_applies") is True:
            merged["is_income_tax_payer"] = True

        return {
            "language": language,
            "intent": intent,
            "extracted_profile": extracted,
            "merged_profile": merged,
            "gemini_configured": self.settings.gemini_configured,
        }

    def _is_scheme_relevant(self, scheme: Scheme, query_lower: str, profile: Dict[str, Any]) -> Optional[str]:
        """Return None if scheme is contextually relevant, else a concise filter reason."""
        sid = scheme.id
        user_state = (profile.get("state") or "").strip().lower()
        scheme_state = (scheme.state_name or "All India").strip().lower()
        urban_rural = (profile.get("urban_or_rural") or "").strip().lower()
        occ = (profile.get("occupation") or "").strip().lower()

        # 1. Location filtering: exclude schemes belonging exclusively to another state
        if user_state and user_state not in ("all", "all india") and scheme_state not in ("all india", user_state):
            return f"State scheme exclusive to {scheme.state_name} (user in {profile.get('state')})"

        # 2. Urban vs Rural filtering
        if urban_rural == "rural" and sid in URBAN_ONLY_IDS:
            return "Urban-only scheme excluded for rural profile"
        if urban_rural == "urban" and sid in RURAL_ONLY_IDS:
            return "Rural-only scheme excluded for urban profile"

        # 3. Academic / Scholarship relevance filtering
        cat_lower = (scheme.category or "").lower()
        is_scholarship = any(kw in cat_lower or kw in scheme.name.lower() for kw in SCHOLARSHIP_CATEGORY_KEYWORDS)
        has_academic_signal = (
            occ == "student"
            or profile.get("is_enrolled_fulltime_degree") is True
            or any(w in query_lower for w in ["student", "scholarship", "college", "school", "university", "study", "छात्र", "छात्रवृत्ति"])
        )
        if is_scholarship and not has_academic_signal:
            return "Academic/scholarship scheme filtered out because no student or education intent was indicated"

        # 4. Girl-child savings / SSY relevance filtering
        has_girl_signal = (
            profile.get("has_girl_child_under_10") is True
            or profile.get("girl_child_age") is not None
            or any(w in query_lower for w in ["girl", "daughter", "beti", "बेटी", "sukanya"])
        )
        if sid in GIRL_CHILD_SAVINGS_IDS and not has_girl_signal:
            return "Girl-child savings scheme filtered out because no eligible daughter/girl-child context was indicated"

        # 5. Maternity scheme filtering
        if sid in MATERNITY_IDS and (profile.get("gender") or "").lower() != "female" and "pregnant" not in query_lower and "maternity" not in query_lower:
            return "Maternity benefit scheme filtered out"

        # 6. No agricultural land explicit filter: evaluate PM-KISAN only as NOT_ELIGIBLE if landless, or filter out of recommendations
        if sid in ("PM_KISAN", "PM_KUSUM", "SOIL_HEALTH_CARD", "PMFBY", "KCC_AGRICULTURE") and profile.get("land_ownership") is False:
            if sid != "PM_KISAN":
                return "Landholding farm scheme filtered out because user has no agricultural land"

        return None

    def identify_relevant_schemes(self, state: AgentState) -> Dict[str, Any]:
        """Node 2: Identify candidate schemes strictly filtered by location, area, and family/life context."""
        query = state.get("query", "")
        q = query.lower()
        profile = state.get("merged_profile") or {}
        all_schemes = self.db.query(Scheme).filter(Scheme.status == "active").all()

        matched_ids = set()
        for scheme_id, keywords in SCHEME_KEYWORD_MAP.items():
            if any(kw in q for kw in keywords):
                matched_ids.add(scheme_id)

        filtered_out: List[Dict[str, str]] = []
        local_match_found = True

        if matched_ids:
            selected = [s for s in all_schemes if s.id in matched_ids]
        elif state.get("intent") == "eligibility_check" or state.get("extracted_profile") or profile:
            selected = []
            for s in all_schemes:
                reason = self._is_scheme_relevant(s, q, profile)
                if reason is None:
                    selected.append(s)
                else:
                    filtered_out.append({"scheme_id": s.id, "reason": reason})
            # For rural/farmer financial assistance, ensure core relevant Central schemes stay at the top
            if profile.get("urban_or_rural") == "rural":
                priority_ids = ["PM_KISAN", "PM_JAY", "PMAY_GRAMIN", "PMFBY", "KCC_AGRICULTURE", "PM_KUSUM", "MGNREGA"]
                selected.sort(key=lambda s: (0 if s.id in priority_ids else 1, priority_ids.index(s.id) if s.id in priority_ids else 99, (s.state_name == "All India"), s.name))
        else:
            stopwords = {
                "what", "which", "when", "where", "how", "tell", "about", "explain", "scheme",
                "schemes", "yojana", "government", "govt", "india", "indian", "please", "give",
                "show", "details", "information", "info", "check", "eligible", "eligibility",
                "required", "documents", "document", "apply", "batao", "mujhe", "meri", "mera",
                "kya", "kaun", "hain", "hai", "ke", "liye", "patra", "for", "the", "and", "are",
                "available", "under", "pradhan", "mantri", "mukhyamantri",
            }
            raw_tokens = re.findall(r"[a-zA-Z0-9\u0900-\u097F]+", q)
            tokens = [t for t in raw_tokens if len(t) > 2 and t not in stopwords]
            min_hits = max(1, (len(tokens) * 2 + 2) // 3) if len(tokens) >= 3 else 1
            scored: List[tuple[int, Scheme]] = []
            for s in all_schemes:
                haystack = f"{s.id} {s.name} {s.name_hi} {s.state_name} {s.category} {s.short_description} {s.target_beneficiaries}".lower()
                score = sum(1 for tok in tokens if tok in haystack)
                if score >= min_hits:
                    scored.append((score, s))
            if scored:
                scored.sort(key=lambda pair: (-pair[0], not pair[1].is_featured, pair[1].name))
                selected = [pair[1] for pair in scored[:8]]
            else:
                selected = []
                local_match_found = False

        lang = state.get("language", "en")
        translator = TranslationService()
        scheme_dicts: List[Dict[str, Any]] = []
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
                    "state_name": s.state_name,
                    "government_level": s.government_level,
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
            "filtered_out_reasons": filtered_out,
            "local_match_found": local_match_found,
            "live_gov_results": [],
            "live_search_mode": "",
            "live_search_summary": "",
        }

    def route_after_relevant_schemes(self, state: AgentState) -> str:
        if not state.get("local_match_found", True):
            return "live_gov_fallback"
        merged = state.get("merged_profile") or {}
        meaningful_keys = [k for k, v in merged.items() if v is not None and v != ""]
        if state.get("intent") == "eligibility_check" or (meaningful_keys and state.get("extracted_profile")) or len(meaningful_keys) >= 2:
            return "check_missing_information"
        return "retrieve_official_evidence"

    def check_missing_information(self, state: AgentState) -> Dict[str, Any]:
        """Node 3: Inspect missing mandatory eligibility conditions across relevant schemes."""
        profile = state.get("merged_profile") or {}
        language = state.get("language", "en")
        missing_map: Dict[str, List[str]] = {}
        for s in (state.get("matched_schemes") or [])[:12]:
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
            if res.status == "POTENTIALLY_ELIGIBLE" and res.missing_information:
                missing_map[s["id"]] = res.missing_information
        return {"missing_fields_by_scheme": missing_map}

    def route_after_missing_check(self, state: AgentState) -> str:
        missing_map = state.get("missing_fields_by_scheme") or {}
        profile = state.get("merged_profile") or {}
        # Ask follow-up clarification questions when key actionable schemes have missing answers
        if any(sid in missing_map for sid in ("PM_KISAN", "PMAY_GRAMIN", "SUKANYA_SAMRIDDHI")) or (
            missing_map and not profile.get("is_income_tax_payer") is False
        ):
            return "ask_followup_question"
        return "evaluate_eligibility"

    def ask_followup_question(self, state: AgentState) -> Dict[str, Any]:
        """Node 4: Generate structured interactive clarification questions for unresolved rules."""
        profile = state.get("merged_profile") or {}
        matched_ids = {s["id"] for s in (state.get("matched_schemes") or [])}
        questions: List[Dict[str, Any]] = []

        # PM-KISAN 5-question interactive clarification (skipping fields already answered!)
        if "PM_KISAN" in matched_ids and profile.get("land_ownership") is not False:
            if profile.get("land_in_own_name") is None:
                questions.append(
                    {
                        "id": "pmkisan_own_name",
                        "scheme_id": "PM_KISAN",
                        "field": "land_in_own_name",
                        "question": "Is the agricultural land registered in your name?",
                        "question_hi": "क्या कृषि भूमि आपके नाम पर दर्ज है?",
                        "options": [
                            {"label": "Yes", "label_hi": "हाँ", "value": "yes"},
                            {"label": "No", "label_hi": "नहीं", "value": "no"},
                            {"label": "Joint ownership", "label_hi": "संयुक्त स्वामित्व", "value": "joint"},
                        ],
                    }
                )
            if profile.get("land_cutoff_compliant") is None:
                questions.append(
                    {
                        "id": "pmkisan_cutoff",
                        "scheme_id": "PM_KISAN",
                        "field": "land_cutoff_compliant",
                        "question": "When did you acquire ownership of the land?",
                        "question_hi": "आपने भूमि का स्वामित्व कब प्राप्त किया?",
                        "options": [
                            {"label": "Before 1 February 2019", "label_hi": "1 फरवरी 2019 से पहले", "value": "before_feb_2019"},
                            {"label": "On or after 1 February 2019", "label_hi": "1 फरवरी 2019 या उसके बाद", "value": "after_feb_2019"},
                            {"label": "Inherited land", "label_hi": "पैतृक / विरासत भूमि", "value": "inherited"},
                            {"label": "Not sure", "label_hi": "निश्चित नहीं", "value": None},
                        ],
                    }
                )
            if profile.get("is_income_tax_payer") is None or profile.get("is_govt_employee") is None:
                questions.append(
                    {
                        "id": "pmkisan_exclusion",
                        "scheme_id": "PM_KISAN",
                        "field": "family_exclusion_applies",
                        "question": "Does anyone in your farmer family fall under a government employee, income-tax payer, or professional exclusion category?",
                        "question_hi": "क्या आपके किसान परिवार में कोई सरकारी कर्मचारी, आयकर दाता या पंजीकृत पेशेवर अपवर्जन श्रेणी में आता है?",
                        "options": [
                            {"label": "Yes", "label_hi": "हाँ", "value": True},
                            {"label": "No", "label_hi": "नहीं", "value": False},
                            {"label": "Not sure", "label_hi": "निश्चित नहीं", "value": None},
                        ],
                    }
                )
            if profile.get("is_land_cultivable") is None:
                questions.append(
                    {
                        "id": "pmkisan_cultivable",
                        "scheme_id": "PM_KISAN",
                        "field": "is_land_cultivable",
                        "question": "Is your land cultivable agricultural land?",
                        "question_hi": "क्या आपकी भूमि खेती योग्य कृषि भूमि है?",
                        "options": [
                            {"label": "Yes", "label_hi": "हाँ", "value": True},
                            {"label": "No", "label_hi": "नहीं", "value": False},
                            {"label": "Not sure", "label_hi": "निश्चित नहीं", "value": None},
                        ],
                    }
                )
            if profile.get("pmkisan_ekyc_status") is None:
                questions.append(
                    {
                        "id": "pmkisan_ekyc",
                        "scheme_id": "PM_KISAN",
                        "field": "pmkisan_ekyc_status",
                        "question": "Have you completed PM-KISAN registration and eKYC?",
                        "question_hi": "क्या आपने पीएम-किसान पंजीकरण और eKYC पूरा कर लिया है?",
                        "options": [
                            {"label": "Both completed", "label_hi": "दोनों पूर्ण", "value": "both_completed"},
                            {"label": "Registration only", "label_hi": "केवल पंजीकरण", "value": "registration_only"},
                            {"label": "Neither", "label_hi": "कोई नहीं", "value": "neither"},
                            {"label": "Not sure", "label_hi": "निश्चित नहीं", "value": "not_sure"},
                        ],
                    }
                )

        # PMAY-G conditional follow-up when rural & housing condition unknown
        if "PMAY_GRAMIN" in matched_ids and profile.get("urban_or_rural") == "rural":
            if profile.get("owns_pucca_house") is None:
                questions.append(
                    {
                        "id": "pmayg_pucca",
                        "scheme_id": "PMAY_GRAMIN",
                        "field": "owns_pucca_house",
                        "question": "For PMAY-G: Does your household already own a pucca (permanent) house?",
                        "question_hi": "PMAY-G के लिए: क्या आपके परिवार के पास पहले से पक्का मकान है?",
                        "options": [
                            {"label": "No (kachcha / houseless)", "label_hi": "नहीं (कच्चा / बेघर)", "value": False},
                            {"label": "Yes", "label_hi": "हाँ", "value": True},
                        ],
                    }
                )
            if profile.get("awaas_plus_listed") is None and len(questions) < 6:
                questions.append(
                    {
                        "id": "pmayg_awaas",
                        "scheme_id": "PMAY_GRAMIN",
                        "field": "awaas_plus_listed",
                        "question": "For PMAY-G: Is your household listed in the SECC 2011 / Awaas+ survey?",
                        "question_hi": "PMAY-G के लिए: क्या आपका परिवार SECC 2011 / आवास+ सर्वेक्षण में सूचीबद्ध है?",
                        "options": [
                            {"label": "Yes", "label_hi": "हाँ", "value": True},
                            {"label": "No", "label_hi": "नहीं", "value": False},
                            {"label": "Not sure", "label_hi": "निश्चित नहीं", "value": None},
                        ],
                    }
                )

        return {"followup_questions": questions[:6]}

    def live_gov_fallback(self, state: AgentState) -> Dict[str, Any]:
        res = self.gov_search.search_official_sources(state.get("query", ""), max_results=4)
        return {
            "live_gov_results": res.get("results", []),
            "live_search_mode": res.get("search_mode", "official_portal_referral"),
            "live_search_summary": res.get("summary_text") or res.get("note", ""),
        }

    def evaluate_eligibility(self, state: AgentState) -> Dict[str, Any]:
        """Node 5: Run deterministic 4-status EligibilityEngine across relevant schemes."""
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
                    "state_name": s.get("state_name", "All India"),
                    "government_level": s.get("government_level", "Central"),
                    "status": res.status,
                    "recommended_action": res.recommended_action,
                    "verification_reason": res.verification_reason,
                    "verification_portal": res.verification_portal,
                    "conditions_passed": res.conditions_passed,
                    "conditions_failed": res.conditions_failed,
                    "missing_information": res.missing_information,
                    "exclusions_triggered": res.exclusions_triggered,
                    "explanation": res.explanation,
                    "official_url": s["official_url"],
                }
            )

        user_state = (profile.get("state") or "").strip().lower()
        priority = {"ELIGIBLE": 0, "POTENTIALLY_ELIGIBLE": 1, "NEEDS_VERIFICATION": 2, "NOT_ELIGIBLE": 3}
        key_order = {"PM_KISAN": 0, "PM_JAY": 1, "PMAY_GRAMIN": 2}
        results.sort(
            key=lambda r: (
                0 if r["scheme_id"] in key_order and r["status"] != "NOT_ELIGIBLE" else 1,
                key_order.get(r["scheme_id"], 99) if r["status"] != "NOT_ELIGIBLE" else 99,
                priority.get(r["status"], 4),
                0 if user_state and (r.get("state_name") or "").lower() == user_state else 1,
                -len(r["conditions_passed"]),
                len(r["missing_information"]),
                r["scheme_name"],
            )
        )
        return {"eligibility_results": results}

    def retrieve_official_evidence(self, state: AgentState) -> Dict[str, Any]:
        """Node 6: Strictly map ChromaDB source passages to each recommended/evaluated scheme."""
        if not state.get("local_match_found", True) and (state.get("live_gov_results") or []):
            return {"retrieved_docs": [], "citations": []}

        query = state.get("query", "")
        elig = state.get("eligibility_results") or []
        matched = state.get("matched_schemes") or []

        # Only retrieve citations for the actual top shown schemes (never random unrelated schemes)
        if elig:
            target_ids = [r["scheme_id"] for r in elig if r["status"] != "NOT_ELIGIBLE"][:5]
            if not target_ids:
                target_ids = [r["scheme_id"] for r in elig[:3]]
        else:
            target_ids = [s["id"] for s in matched[:5]]

        docs: List[Dict[str, Any]] = []
        citations: List[Dict[str, Any]] = []
        seen_scheme_ids = set()

        for sid in target_ids:
            hits = self.rag_service.retrieve(query=query or sid, k=1, scheme_id=sid)
            for d in hits:
                meta = d.get("metadata", {})
                # Enforce strict scheme_id binding so unrelated schemes never leak into citations
                if meta.get("scheme_id") != sid or sid in seen_scheme_ids:
                    continue
                seen_scheme_ids.add(sid)
                docs.append(d)
                citations.append(
                    {
                        "scheme_id": sid,
                        "scheme_name": meta.get("scheme_name"),
                        "document_name": meta.get("document_name", "Official Reference"),
                        "source_url": meta.get("source_url", ""),
                        "page_number": meta.get("page_number", 1),
                        "last_verified_at": meta.get("last_verified_at"),
                        "snippet": (d.get("text") or "")[:240],
                    }
                )

        return {"retrieved_docs": docs, "citations": citations}

    def generate_explanation(self, state: AgentState) -> Dict[str, Any]:
        """Node 7: Generate grounded explanation + per-scheme evidence cards + follow-up clarification."""
        live_hits = state.get("live_gov_results") or []
        lang = state.get("language", "en")
        gemini_available = self.settings.gemini_configured

        if live_hits and not (state.get("matched_schemes") or []):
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
                    "Click **Save to PolicyLens Database** below any verified result card to index its rules into SQLite and ChromaDB.",
                ]
            )
            reply = "\n".join(lines)
            if lang != "en":
                reply = TranslationService().translate_text(reply, lang)
            mode = state.get("live_search_mode") or "official_portal_referral"
            return {
                "draft_reply": reply,
                "final_reply": reply,
                "ai_mode": mode,
                "scheme_cards": [],
                "gemini_configured": gemini_available,
            }

        citations = state.get("citations") or []
        cit_by_scheme: Dict[str, List[Dict[str, Any]]] = {}
        for c in citations:
            if c.get("scheme_id"):
                cit_by_scheme.setdefault(c["scheme_id"], []).append(c)

        elig_list = state.get("eligibility_results") or []
        for r in elig_list:
            r["evidence"] = cit_by_scheme.get(r["scheme_id"], [])

        reply, ai_mode = self.gemini_service.generate_grounded_answer(
            query=state.get("query", ""),
            language=lang,
            intent=state.get("intent", "scheme_discovery"),
            retrieved_docs=state.get("retrieved_docs") or [],
            scheme_summaries=state.get("matched_schemes") or [],
            eligibility_results=elig_list,
            history=state.get("chat_history") or [],
        )

        # Ensure official portal disclaimer is always present
        if "official" not in reply.lower() and "आधिकारिक" not in reply and "पोर्टल" not in reply:
            reply += f"\n\n*{get_disclaimer(lang)}*"

        # Build cards in strict ranked order with per-scheme evidence attached
        elig_map = {r["scheme_id"]: r for r in elig_list}
        matched_map = {s["id"]: s for s in (state.get("matched_schemes") or [])}
        if elig_list:
            ranked_elig = [r for r in elig_list if r["status"] != "NOT_ELIGIBLE"] or elig_list
            ordered_schemes = [matched_map[r["scheme_id"]] for r in ranked_elig if r["scheme_id"] in matched_map]
        else:
            ordered_schemes = list(state.get("matched_schemes") or [])

        cards: List[Dict[str, Any]] = []
        for s in ordered_schemes[:5]:
            er = elig_map.get(s["id"], {})
            cards.append(
                {
                    "id": s["id"],
                    "name": s["name"],
                    "name_hi": s["name_hi"],
                    "category": s["category"],
                    "benefits": s["benefits"],
                    "official_url": s["official_url"],
                    "eligibility_status": er.get("status"),
                    "recommended_action": er.get("recommended_action"),
                    "verification_portal": er.get("verification_portal"),
                    "evidence": cit_by_scheme.get(s["id"], []),
                }
            )

        return {
            "draft_reply": reply,
            "final_reply": reply,
            "ai_mode": ai_mode,
            "gemini_configured": gemini_available,
            "scheme_cards": cards,
            "validation_notes": ["Strict scheme-to-evidence binding applied."],
        }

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
