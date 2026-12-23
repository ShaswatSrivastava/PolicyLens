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
    "AGRI_INFRA_FUND": ["agri infra", "agriculture infrastructure fund", "aif"],
    "DDU_GKY": ["ddu-gky", "ddugky", "deen dayal upadhyaya grameen kaushalya"],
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
EMPLOYMENT_SKILL_IDS = {"DDU_GKY", "PMKVY_4", "MGNREGA"}


def map_intent_sector(category: str) -> str:
    """Map DB category labels onto clear citizen-facing intent sectors."""
    cat = (category or "").lower()
    if "agri" in cat:
        return "Agriculture"
    if "hous" in cat:
        return "Housing"
    if "health" in cat:
        return "Healthcare"
    if "educ" in cat or "scholar" in cat:
        return "Education"
    if "skill" in cat or "employ" in cat:
        return "Employment & Skill Development"
    return "Financial Security"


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

        # Age extraction (handles "age: 28", "age 28", "28 years old", "28-year-old", "28 yrs")
        age_match = re.search(
            r"(?:age(?:\s+is)?|aged|umar|उम्र)\s*[:=]?\s*(\d{1,2})\b|\b(\d{1,2})[\s-]*(?:years?[\s-]*old|yrs?[\s-]*old|yrs|years?|saal|sal|वर्ष|साल)\b",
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

        # Land ownership + registered owner distinction (own name vs father/family member)
        if any(neg in q for neg in ["no agricultural land", "no land", "landless", "don't own land", "without land", "भूमिहीन"]):
            extracted["land_ownership"] = False
        elif any(w in q for w in ["acre", "acres", "hectare", "bigha", "own land", "owns 2 acres", "landowner", "zameen", "जमीन", "एकड़"]):
            extracted["land_ownership"] = True
            if "occupation" not in extracted:
                extracted["occupation"] = "farmer"
            if any(rel in q for rel in ["through father", "through my father", "through his father", "father's name", "father name", "in father", "parent's name", "family member's name"]):
                extracted["land_in_own_name"] = "father_or_family"

        # Housing hints
        if any(neg in q for neg in ["no permanent house", "no pucca house", "kachcha house", "houseless", "homeless", "without a house", "कच्चा मकान", "बेघर"]):
            extracted["owns_pucca_house"] = False
        elif any(pos in q for pos in ["own pucca house", "have a pucca house", "already own a house"]):
            extracted["owns_pucca_house"] = True

        # Employment / Skill training explicit interest
        if any(w in q for w in ["skill training", "skill development", "job placement", "want a job", "looking for employment", "employment assistance", "kaushal", "rojgar", "प्रशिक्षण", "रोजगार"]):
            extracted["wants_skill_or_employment"] = True

        # Agricultural infrastructure explicit project hints
        if any(w in q for w in ["cold storage", "warehouse", "godown", "ripening chamber", "silo", "agro processing", "infrastructure project"]):
            extracted["has_agri_infra_project"] = True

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

        # Map composite family exclusion answer cleanly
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
        """Return None if scheme is contextually relevant, else a concise exclusion reason."""
        sid = scheme.id
        user_state = (profile.get("state") or "").strip().lower()
        scheme_state = (scheme.state_name or "All India").strip().lower()
        urban_rural = (profile.get("urban_or_rural") or "").strip().lower()
        occ = (profile.get("occupation") or "").strip().lower()

        if user_state and user_state not in ("all", "all india") and scheme_state not in ("all india", user_state):
            return f"State scheme exclusive to {scheme.state_name} (user in {profile.get('state')})"

        if urban_rural == "rural" and sid in URBAN_ONLY_IDS:
            return "Urban-only scheme excluded for rural profile"
        if urban_rural == "urban" and sid in RURAL_ONLY_IDS:
            return "Rural-only scheme excluded for urban profile"

        # Academic / Scholarship filter
        cat_lower = (scheme.category or "").lower()
        is_scholarship = any(kw in cat_lower or kw in scheme.name.lower() for kw in SCHOLARSHIP_CATEGORY_KEYWORDS)
        has_academic_signal = (
            occ == "student"
            or profile.get("is_enrolled_fulltime_degree") is True
            or any(w in query_lower for w in ["student", "scholarship", "college", "school", "university", "study", "छात्र", "छात्रवृत्ति"])
        )
        if is_scholarship and not has_academic_signal:
            return "Academic/scholarship scheme filtered out because no student or education intent was indicated"

        # Girl-child savings filter
        has_girl_signal = (
            profile.get("has_girl_child_under_10") is True
            or profile.get("girl_child_age") is not None
            or any(w in query_lower for w in ["girl", "daughter", "beti", "बेटी", "sukanya"])
        )
        if sid in GIRL_CHILD_SAVINGS_IDS and not has_girl_signal:
            return "Girl-child savings scheme filtered out because no daughter/girl-child context was indicated"

        # Maternity filter
        if sid in MATERNITY_IDS and (profile.get("gender") or "").lower() != "female" and "pregnant" not in query_lower and "maternity" not in query_lower:
            return "Maternity benefit scheme filtered out"

        # Employment / Skill training filter (never surface DDU-GKY/PMKVY as direct financial assistance)
        is_employment_scheme = "skill" in cat_lower or "employ" in cat_lower or sid in EMPLOYMENT_SKILL_IDS
        wants_employment = profile.get("wants_skill_or_employment") is True
        if is_employment_scheme and not wants_employment:
            return "Skill/employment training scheme excluded because user did not request skill training or employment assistance"

        # Farm landholding schemes when user explicitly owns NO agricultural land
        if sid in ("PM_KUSUM", "SOIL_HEALTH_CARD", "PMFBY", "KCC_AGRICULTURE") and profile.get("land_ownership") is False:
            return "Landholding farm scheme filtered out because user has no agricultural land"

        return None

    def _to_scheme_dict(self, s: Scheme, lang: str, translator: TranslationService) -> Dict[str, Any]:
        loc_name = s.name
        loc_benefits = s.benefits
        loc_elig = s.eligibility_summary
        if lang not in ("en", "hi"):
            loc = translator.get_localized_scheme(self.db, s, lang)
            loc_name = loc["name"]
            loc_benefits = loc["benefits"]
            loc_elig = loc["eligibility_summary"]
        return {
            "id": s.id,
            "name": loc_name,
            "name_hi": s.name_hi,
            "category": s.category,
            "intent_sector": map_intent_sector(s.category),
            "state_name": s.state_name,
            "government_level": s.government_level,
            "benefits": loc_benefits,
            "benefits_hi": s.benefits_hi,
            "eligibility_summary": loc_elig,
            "eligibility_summary_hi": s.eligibility_summary_hi,
            "official_url": s.official_url,
            "rule_definition": s.eligibility_rule.rule_definition if s.eligibility_rule else None,
        }

    def identify_relevant_schemes(self, state: AgentState) -> Dict[str, Any]:
        """Node 2: Filter schemes by location, rural/urban, and user objective; separate Employment opportunities."""
        query = state.get("query", "")
        q = query.lower()
        profile = state.get("merged_profile") or {}
        all_schemes = self.db.query(Scheme).filter(Scheme.status == "active").all()

        matched_ids = set()
        for scheme_id, keywords in SCHEME_KEYWORD_MAP.items():
            if any(kw in q for kw in keywords):
                matched_ids.add(scheme_id)

        filtered_out: List[Dict[str, str]] = []
        primary_selected: List[Scheme] = []
        other_opp_selected: List[Scheme] = []
        local_match_found = True

        if matched_ids:
            primary_selected = [s for s in all_schemes if s.id in matched_ids]
        elif state.get("intent") == "eligibility_check" or state.get("extracted_profile") or profile:
            for s in all_schemes:
                reason = self._is_scheme_relevant(s, q, profile)
                if reason is not None:
                    filtered_out.append({"scheme_id": s.id, "reason": reason})
                    continue
                if map_intent_sector(s.category) == "Employment & Skill Development":
                    other_opp_selected.append(s)
                else:
                    primary_selected.append(s)

            if profile.get("urban_or_rural") == "rural":
                priority_ids = [
                    "PM_KISAN", "PM_JAY", "PMAY_GRAMIN", "KCC_AGRICULTURE",
                    "PMFBY", "PM_KUSUM", "AGRI_INFRA_FUND", "PM_SYM", "PMJJBY", "PMSBY",
                ]
                primary_selected.sort(
                    key=lambda s: (
                        0 if s.id in priority_ids else 1,
                        priority_ids.index(s.id) if s.id in priority_ids else 99,
                        (s.state_name == "All India"),
                        s.name,
                    )
                )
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
                primary_selected = [pair[1] for pair in scored[:8]]
            else:
                local_match_found = False

        lang = state.get("language", "en")
        translator = TranslationService()
        return {
            "matched_schemes": [self._to_scheme_dict(s, lang, translator) for s in primary_selected],
            "other_opportunity_schemes": [self._to_scheme_dict(s, lang, translator) for s in other_opp_selected],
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
        for s in (state.get("matched_schemes") or [])[:15]:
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
        if missing_map:
            return "ask_followup_question"
        return "evaluate_eligibility"

    def ask_followup_question(self, state: AgentState) -> Dict[str, Any]:
        """Node 4: Generate dynamic clarification questions ONLY for the relevant schemes being evaluated."""
        profile = state.get("merged_profile") or {}
        matched_ids = {s["id"] for s in (state.get("matched_schemes") or [])}
        missing_map = state.get("missing_fields_by_scheme") or {}
        questions: List[Dict[str, Any]] = []

        # 1. PM-KISAN dynamic questions (including applicant vs father/family-member distinction)
        if "PM_KISAN" in matched_ids and "PM_KISAN" in missing_map and profile.get("land_ownership") is not False:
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
                            {"label": "No (father / family member's name)", "label_hi": "नहीं (पिता / परिवार सदस्य के नाम)", "value": "father_or_family"},
                            {"label": "Joint ownership", "label_hi": "संयुक्त स्वामित्व", "value": "joint"},
                        ],
                    }
                )
            elif profile.get("land_in_own_name") == "father_or_family":
                questions.append(
                    {
                        "id": "pmkisan_father_mutation",
                        "scheme_id": "PM_KISAN",
                        "field": "land_in_own_name",
                        "question": "Since land is currently in your father's name: is any share recorded/mutated in your own name, or are you checking for your father as the registered farmer family unit?",
                        "question_hi": "भूमि पिता के नाम दर्ज है: क्या कोई हिस्सा आपके नाम पर दर्ज है, या आप पंजीकृत किसान परिवार इकाई (पिता) के लिए जांच रहे हैं?",
                        "options": [
                            {"label": "Recorded in my own/joint name too", "label_hi": "मेरे नाम/संयुक्त नाम भी दर्ज है", "value": "joint"},
                            {"label": "Only in father's name (applicant is separate adult)", "label_hi": "केवल पिता के नाम दर्ज है", "value": "father_or_family"},
                        ],
                    }
                )
            if profile.get("land_cutoff_compliant") is None:
                questions.append(
                    {
                        "id": "pmkisan_cutoff",
                        "scheme_id": "PM_KISAN",
                        "field": "land_cutoff_compliant",
                        "question": "When did the registered farmer family acquire ownership of the land?",
                        "question_hi": "भूमि का स्वामित्व कब प्राप्त हुआ?",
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
                        "question": "Does anyone in the farmer family fall under a government employee, income-tax payer, or professional exclusion category?",
                        "question_hi": "क्या परिवार में कोई सरकारी कर्मचारी, आयकर दाता या पंजीकृत पेशेवर अपवर्जन श्रेणी में आता है?",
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
                        "question": "Is the land cultivable agricultural land?",
                        "question_hi": "क्या भूमि खेती योग्य कृषि भूमि है?",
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
                        "question": "Have PM-KISAN registration and Aadhaar eKYC been completed?",
                        "question_hi": "क्या पीएम-किसान पंजीकरण और आधार eKYC पूर्ण हैं?",
                        "options": [
                            {"label": "Both completed", "label_hi": "दोनों पूर्ण", "value": "both_completed"},
                            {"label": "Registration only", "label_hi": "केवल पंजीकरण", "value": "registration_only"},
                            {"label": "Neither", "label_hi": "कोई नहीं", "value": "neither"},
                            {"label": "Not sure", "label_hi": "निश्चित नहीं", "value": "not_sure"},
                        ],
                    }
                )

        # 2. Agriculture Infrastructure Fund (AIF) project & financing questions
        if "AGRI_INFRA_FUND" in matched_ids and "AGRI_INFRA_FUND" in missing_map:
            if profile.get("has_agri_infra_project") is None:
                questions.append(
                    {
                        "id": "aif_project",
                        "scheme_id": "AGRI_INFRA_FUND",
                        "field": "has_agri_infra_project",
                        "question": "For Agriculture Infrastructure Fund (AIF): Are you planning to establish an agricultural infrastructure project?",
                        "question_hi": "कृषि अवसंरचना कोष (AIF) के लिए: क्या आप कोई कृषि अवसंरचना परियोजना स्थापित करने की योजना बना रहे हैं?",
                        "options": [
                            {"label": "Yes", "label_hi": "हाँ", "value": True},
                            {"label": "No", "label_hi": "नहीं", "value": False},
                        ],
                    }
                )
            if profile.get("agri_infra_project_type") is None and profile.get("has_agri_infra_project") is not False:
                questions.append(
                    {
                        "id": "aif_type",
                        "scheme_id": "AGRI_INFRA_FUND",
                        "field": "agri_infra_project_type",
                        "question": "What type of AIF infrastructure project are you planning?",
                        "question_hi": "आप किस प्रकार की कृषि अवसंरचना परियोजना की योजना बना रहे हैं?",
                        "options": [
                            {"label": "Warehouse / Godown", "label_hi": "गोदाम / वेयरहाउस", "value": "warehouse"},
                            {"label": "Cold Storage / Silo", "label_hi": "कोल्ड स्टोरेज / साइलो", "value": "cold_storage"},
                            {"label": "Sorting / Processing Unit", "label_hi": "प्रसंस्करण / ग्रेडिंग यूनिट", "value": "primary_processing"},
                            {"label": "Custom Hiring / Other Eligible Infra", "label_hi": "कस्टम हायरिंग / अन्य पात्र परियोजना", "value": "custom_hiring"},
                        ],
                    }
                )
            if profile.get("agri_infra_estimated_investment") is None and profile.get("has_agri_infra_project") is not False:
                questions.append(
                    {
                        "id": "aif_investment",
                        "scheme_id": "AGRI_INFRA_FUND",
                        "field": "agri_infra_estimated_investment",
                        "question": "What is the estimated project investment / financing requirement?",
                        "question_hi": "प्रस्तावित परियोजना का अनुमानित निवेश / ऋण आवश्यकता क्या है?",
                        "options": [
                            {"label": "Up to ₹10 lakh", "label_hi": "₹10 लाख तक", "value": 1000000},
                            {"label": "₹10 lakh – ₹50 lakh", "label_hi": "₹10 – ₹50 लाख", "value": 3000000},
                            {"label": "₹50 lakh – ₹2 crore", "label_hi": "₹50 लाख – ₹2 करोड़", "value": 10000000},
                        ],
                    }
                )
            if profile.get("agri_infra_entity_type") is None and profile.get("has_agri_infra_project") is not False:
                questions.append(
                    {
                        "id": "aif_entity",
                        "scheme_id": "AGRI_INFRA_FUND",
                        "field": "agri_infra_entity_type",
                        "question": "Are you applying as an individual farmer, FPO, cooperative, or another eligible entity?",
                        "question_hi": "आप किस आवेदक श्रेणी के रूप में आवेदन कर रहे हैं?",
                        "options": [
                            {"label": "Individual Farmer", "label_hi": "व्यक्तिगत किसान", "value": "farmer"},
                            {"label": "FPO", "label_hi": "एफपीओ (FPO)", "value": "fpo"},
                            {"label": "Cooperative / PACS", "label_hi": "सहकारी समिति / PACS", "value": "cooperative"},
                            {"label": "Agri-Entrepreneur / SHG", "label_hi": "कृषि-उद्यमी / SHG", "value": "agri_entrepreneur"},
                        ],
                    }
                )

        # 3. PMAY-G dynamic rural housing & Awaas+ questions
        if "PMAY_GRAMIN" in matched_ids and "PMAY_GRAMIN" in missing_map and profile.get("urban_or_rural") == "rural":
            if profile.get("owns_pucca_house") is None:
                questions.append(
                    {
                        "id": "pmayg_pucca",
                        "scheme_id": "PMAY_GRAMIN",
                        "field": "owns_pucca_house",
                        "question": "For PMAY-G (separate from agricultural land): Does your household own a pucca (permanent) house?",
                        "question_hi": "PMAY-G के लिए (कृषि भूमि से अलग): क्या आपके परिवार के पास पहले से पक्का मकान है?",
                        "options": [
                            {"label": "No (kachcha / houseless)", "label_hi": "नहीं (कच्चा / बेघर)", "value": False},
                            {"label": "Yes", "label_hi": "हाँ", "value": True},
                        ],
                    }
                )
            if profile.get("awaas_plus_listed") is None:
                questions.append(
                    {
                        "id": "pmayg_awaas",
                        "scheme_id": "PMAY_GRAMIN",
                        "field": "awaas_plus_listed",
                        "question": "For PMAY-G: Is your household listed in the SECC 2011 / Awaas+ beneficiary identification survey?",
                        "question_hi": "PMAY-G के लिए: क्या आपका परिवार SECC 2011 / आवास+ लाभार्थी सूची में शामिल है?",
                        "options": [
                            {"label": "Yes", "label_hi": "हाँ", "value": True},
                            {"label": "No", "label_hi": "नहीं", "value": False},
                            {"label": "Not sure", "label_hi": "निश्चित नहीं", "value": None},
                        ],
                    }
                )
            if profile.get("owns_excess_irrigated_land") is None:
                questions.append(
                    {
                        "id": "pmayg_land_limit",
                        "scheme_id": "PMAY_GRAMIN",
                        "field": "owns_excess_irrigated_land",
                        "question": "For PMAY-G exclusion check: Does your household own 2.5+ acres of irrigated land (with irrigation equipment) or 5+ acres unirrigated land?",
                        "question_hi": "PMAY-G अपवर्जन जांच: क्या परिवार के पास 2.5+ एकड़ सिंचित या 5+ एकड़ असिंचित भूमि है?",
                        "options": [
                            {"label": "No (within limit / 2 acres)", "label_hi": "नहीं (सीमा के भीतर)", "value": False},
                            {"label": "Yes (exceeds limit)", "label_hi": "हाँ (सीमा से अधिक)", "value": True},
                        ],
                    }
                )

        # 4. PM-KUSUM component & State Implementing Agency questions
        if "PM_KUSUM" in matched_ids and "PM_KUSUM" in missing_map and profile.get("land_ownership") is not False:
            if profile.get("pmkusum_component_interest") is None:
                questions.append(
                    {
                        "id": "pmkusum_component",
                        "scheme_id": "PM_KUSUM",
                        "field": "pmkusum_component_interest",
                        "question": "For PM-KUSUM: Which solar agriculture component are you looking for?",
                        "question_hi": "PM-KUSUM के लिए: आप किस सोलर कृषि घटक के लिए आवेदन करना चाहते हैं?",
                        "options": [
                            {"label": "Standalone Solar Pump (Component B)", "label_hi": "स्टैंडअलोन सोलर पंप (घटक B)", "value": "component_b_standalone_pump"},
                            {"label": "Solarize Existing Grid Pump (Component C)", "label_hi": "मौजूदा ग्रिड पंप सौरीकरण (घटक C)", "value": "component_c_grid_pump_solarization"},
                            {"label": "Barren-Land Solar Plant (Component A)", "label_hi": "बंजर भूमि सोलर प्लांट (घटक A)", "value": "component_a_solar_plant"},
                        ],
                    }
                )
            if profile.get("has_irrigation_or_pump_need") is None:
                questions.append(
                    {
                        "id": "pmkusum_pump_need",
                        "scheme_id": "PM_KUSUM",
                        "field": "has_irrigation_or_pump_need",
                        "question": "Do you have an active agricultural irrigation pump requirement on your farm?",
                        "question_hi": "क्या आपके खेत में सिंचाई हेतु कृषि पंप लगाने या सौरीकरण की आवश्यकता है?",
                        "options": [
                            {"label": "Yes", "label_hi": "हाँ", "value": True},
                            {"label": "No", "label_hi": "नहीं", "value": False},
                        ],
                    }
                )

        return {"followup_questions": questions[:10]}

    def live_gov_fallback(self, state: AgentState) -> Dict[str, Any]:
        res = self.gov_search.search_official_sources(state.get("query", ""), max_results=4)
        return {
            "live_gov_results": res.get("results", []),
            "live_search_mode": res.get("search_mode", "official_portal_referral"),
            "live_search_summary": res.get("summary_text") or res.get("note", ""),
        }

    def _evaluate_list(self, scheme_list: List[Dict[str, Any]], profile: Dict[str, Any], language: str) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for s in scheme_list:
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
            explanation = res.explanation
            if s["id"] == "PM_KISAN" and profile.get("land_in_own_name") == "father_or_family":
                explanation = (
                    "Land is stated to be in your father's/family member's name. Under PM-KISAN, benefits apply to the "
                    "registered landholding farmer family unit (father, mother, minor children), so an adult applicant cannot "
                    "be assumed separately eligible unless agricultural land is recorded in their own/joint name."
                )
            results.append(
                {
                    "scheme_id": res.scheme_id,
                    "scheme_name": res.scheme_name,
                    "scheme_name_hi": res.scheme_name_hi,
                    "intent_sector": s.get("intent_sector") or map_intent_sector(s.get("category", "")),
                    "state_name": s.get("state_name", "All India"),
                    "government_level": s.get("government_level", "Central"),
                    "status": res.status,
                    "recommended_action": res.recommended_action,
                    "verification_reason": res.verification_reason,
                    "verification_portal": res.verification_portal,
                    "conditions_passed": res.conditions_passed,
                    "conditions_failed": res.conditions_failed,
                    "missing_information": res.missing_information,
                    "missing_count": res.missing_count,
                    "exclusions_triggered": res.exclusions_triggered,
                    "explanation": explanation,
                    "official_url": s["official_url"],
                }
            )
        return results

    def evaluate_eligibility(self, state: AgentState) -> Dict[str, Any]:
        """Node 5: Run deterministic 4-status EligibilityEngine across primary and secondary opportunities."""
        language = state.get("language", "en")
        profile = state.get("merged_profile") or {}
        results = self._evaluate_list(state.get("matched_schemes") or [], profile, language)
        other_opps = self._evaluate_list(state.get("other_opportunity_schemes") or [], profile, language)

        user_state = (profile.get("state") or "").strip().lower()
        priority = {"ELIGIBLE": 0, "POTENTIALLY_ELIGIBLE": 1, "NEEDS_VERIFICATION": 2, "NOT_ELIGIBLE": 3}
        key_order = {"PM_KISAN": 0, "PM_JAY": 1, "PMAY_GRAMIN": 2, "KCC_AGRICULTURE": 3, "AGRI_INFRA_FUND": 4}
        results.sort(
            key=lambda r: (
                0 if r["scheme_id"] in key_order and r["status"] != "NOT_ELIGIBLE" else 1,
                key_order.get(r["scheme_id"], 99) if r["status"] != "NOT_ELIGIBLE" else 99,
                priority.get(r["status"], 4),
                0 if user_state and (r.get("state_name") or "").lower() == user_state else 1,
                -len(r["conditions_passed"]),
                r["missing_count"],
                r["scheme_name"],
            )
        )

        # Group positive/investigable results cleanly by intent sector
        categorized: Dict[str, List[Dict[str, Any]]] = {}
        for r in results:
            if r["status"] == "NOT_ELIGIBLE":
                continue
            sec = r.get("intent_sector", "Financial Security")
            categorized.setdefault(sec, []).append(r)

        return {
            "eligibility_results": results,
            "other_opportunities": [o for o in other_opps if o["status"] != "NOT_ELIGIBLE"],
            "categorized_recommendations": categorized,
        }

    @staticmethod
    def _extract_quoted_passage(
        chunk_text: str,
        condition_text: str,
        exclude_passages: Optional[set] = None,
    ) -> str:
        """Extract the best matching distinct eligibility/exclusion line from chunk_text without application steps."""
        lines = [ln.strip() for ln in chunk_text.splitlines() if ln.strip()]
        filtered_lines: List[str] = []
        skip_mode = False
        for ln in lines:
            low = ln.lower()
            if low.startswith("[application_instructions]") or low.startswith("application procedure"):
                skip_mode = True
                continue
            if low.startswith("[") and low.endswith("]"):
                skip_mode = False
                continue
            if not skip_mode:
                filtered_lines.append(ln)

        cond_tokens = {w for w in re.findall(r"[a-zA-Z0-9]{3,}", condition_text.lower())}
        excluded = exclude_passages or set()
        candidates: List[tuple] = []
        for ln in filtered_lines:
            ln_low = ln.lower()
            if ln_low.startswith(("scheme id:", "scheme name", "official portal", "verification source", "last verified")):
                continue
            if ln[:240] in excluded:
                continue
            score = sum(1 for tok in cond_tokens if tok in ln_low)
            candidates.append((score, ln[:240]))
        if candidates:
            candidates.sort(key=lambda item: -item[0])
            return candidates[0][1]
        if exclude_passages is not None:
            return ""
        return " | ".join(filtered_lines[:2])[:240] if filtered_lines else chunk_text[:200]

    def retrieve_official_evidence(self, state: AgentState) -> Dict[str, Any]:
        """Node 6: Map each eligibility condition to non-application evidence with document, page, and quote."""
        if not state.get("local_match_found", True) and (state.get("live_gov_results") or []):
            return {"retrieved_docs": [], "citations": []}

        query = state.get("query", "")
        elig = state.get("eligibility_results") or []
        other_opps = state.get("other_opportunities") or []
        matched = state.get("matched_schemes") or []

        if elig:
            target_results = [r for r in elig if r["status"] != "NOT_ELIGIBLE"][:6] or elig[:3]
            target_ids = [r["scheme_id"] for r in target_results] + [o["scheme_id"] for o in other_opps[:2]]
        else:
            target_results = []
            target_ids = [s["id"] for s in matched[:5]]

        docs: List[Dict[str, Any]] = []
        citations: List[Dict[str, Any]] = []
        chunks_by_scheme: Dict[str, List[Dict[str, Any]]] = {}
        seen_scheme_ids = set()

        for sid in target_ids:
            hits = self.rag_service.retrieve(
                query=query or sid,
                k=3,
                scheme_id=sid,
                exclude_application_instructions=True,
            )
            scheme_hits = [h for h in hits if (h.get("metadata") or {}).get("scheme_id") == sid]
            if not scheme_hits:
                continue
            chunks_by_scheme[sid] = scheme_hits
            if sid not in seen_scheme_ids:
                seen_scheme_ids.add(sid)
                top = scheme_hits[0]
                meta = top.get("metadata", {})
                docs.append(top)
                citations.append(
                    {
                        "scheme_id": sid,
                        "scheme_name": meta.get("scheme_name"),
                        "document_name": meta.get("document_name", "Official Reference"),
                        "source_url": meta.get("source_url", ""),
                        "page_number": meta.get("page_number", 1),
                        "last_verified_at": meta.get("last_verified_at"),
                        "snippet": self._extract_quoted_passage(top.get("text") or "", query),
                    }
                )

        # Bind per-condition quoted evidence directly onto each evaluated scheme
        for r in elig + other_opps:
            sid = r["scheme_id"]
            scheme_chunks = chunks_by_scheme.get(sid) or []
            cond_evidence: List[Dict[str, Any]] = []
            conditions_all = (r.get("conditions_passed") or []) + (r.get("missing_information") or []) + (r.get("conditions_failed") or [])
            if scheme_chunks:
                combined_text = "\n".join(c.get("text") or "" for c in scheme_chunks)
                top_meta = scheme_chunks[0].get("metadata") or {}
                used_passages: set = set()
                for cond_desc in conditions_all[:6]:
                    passage = self._extract_quoted_passage(combined_text, cond_desc, exclude_passages=used_passages)
                    if not passage:
                        continue
                    used_passages.add(passage)
                    cond_evidence.append(
                        {
                            "condition": cond_desc,
                            "document_name": top_meta.get("document_name", f"{r['scheme_name']} Official Reference"),
                            "page_number": int(top_meta.get("page_number", 1) or 1),
                            "source_url": top_meta.get("source_url") or r.get("official_url", ""),
                            "quoted_passage": passage,
                        }
                    )
            r["condition_evidence"] = cond_evidence

        return {"retrieved_docs": docs, "citations": citations}

    def generate_explanation(self, state: AgentState) -> Dict[str, Any]:
        """Node 7: Generate sector-grouped grounded explanation + per-condition evidence + follow-ups."""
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
            lines.extend(["", "Click **Save to PolicyLens Database** below any verified result card to index its rules."])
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
            other_opportunities=state.get("other_opportunities") or [],
        )

        if "official" not in reply.lower() and "आधिकारिक" not in reply and "पोर्टल" not in reply:
            reply += f"\n\n*{get_disclaimer(lang)}*"

        elig_map = {r["scheme_id"]: r for r in elig_list}
        matched_map = {s["id"]: s for s in (state.get("matched_schemes") or [])}
        if elig_list:
            ranked_elig = [r for r in elig_list if r["status"] != "NOT_ELIGIBLE"] or elig_list
            ordered_schemes = [matched_map[r["scheme_id"]] for r in ranked_elig if r["scheme_id"] in matched_map]
        else:
            ordered_schemes = list(state.get("matched_schemes") or [])

        cards: List[Dict[str, Any]] = []
        for s in ordered_schemes[:6]:
            er = elig_map.get(s["id"], {})
            cards.append(
                {
                    "id": s["id"],
                    "name": s["name"],
                    "name_hi": s["name_hi"],
                    "category": s["category"],
                    "intent_sector": s.get("intent_sector") or map_intent_sector(s["category"]),
                    "benefits": s["benefits"],
                    "official_url": s["official_url"],
                    "eligibility_status": er.get("status"),
                    "recommended_action": er.get("recommended_action"),
                    "verification_portal": er.get("verification_portal"),
                    "missing_count": er.get("missing_count", len(er.get("missing_information") or [])),
                    "missing_information": er.get("missing_information") or [],
                    "evidence": cit_by_scheme.get(s["id"], []),
                    "condition_evidence": er.get("condition_evidence") or [],
                }
            )

        return {
            "draft_reply": reply,
            "final_reply": reply,
            "ai_mode": ai_mode,
            "gemini_configured": gemini_available,
            "scheme_cards": cards,
            "validation_notes": ["Strict per-condition non-application evidence applied."],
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
