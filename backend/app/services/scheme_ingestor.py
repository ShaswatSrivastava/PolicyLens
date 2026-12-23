"""Dynamic New-Scheme Ingestion Pipeline using Gemini Structured Output + ChromaDB."""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.eligibility import EligibilityRule
from app.models.scheme import RequiredDocument, Scheme
from app.services.rag_service import RAGService

logger = logging.getLogger(__name__)


class ParsedRuleCondition(BaseModel):
    field: str = Field(description="Profile field name e.g. age, annual_income, occupation, urban_or_rural, land_ownership, is_income_tax_payer")
    operator: str = Field(description="One of: gt, lt, gte, lte, eq, neq, in, not_in, between")
    value: Any = Field(description="Threshold value, boolean, string, or [min, max] list for between")
    description: str
    description_hi: str = ""


class ParsedRequiredDocument(BaseModel):
    document_name: str
    document_name_hi: str = ""
    description: str
    is_mandatory: bool = True
    condition_note: Optional[str] = None


class ParsedSchemePayload(BaseModel):
    scheme_id: str = Field(description="Uppercase underscore identifier, e.g. PM_MUDRA_YOJANA")
    name: str
    name_hi: str = ""
    short_description: str
    short_description_hi: str = ""
    description: str
    description_hi: str = ""
    department: str = "Government of India"
    government_level: str = "Central"
    state_name: str = "All India"
    category: str = "Social Security"
    benefit_type: str = "Financial Assistance"
    target_beneficiaries: str = "Eligible Indian Citizens"
    benefits: str
    benefits_hi: str = ""
    eligibility_summary: str
    eligibility_summary_hi: str = ""
    exclusion_summary: List[str] = []
    application_process: List[str] = []
    important_dates: str = "Check official government portal"
    official_url: str = "https://www.myscheme.gov.in"
    inclusion_rules: List[ParsedRuleCondition] = []
    exclusion_rules: List[ParsedRuleCondition] = []
    required_documents: List[ParsedRequiredDocument] = []


def _strip_html(html: str) -> str:
    """Extract clean readable text from HTML pages."""
    cleaned = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", html)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


class SchemeIngestor:
    """Parses scheme URLs or text into structured rules, saves to SQL, and indexes in ChromaDB."""

    def __init__(self, rag_service: Optional[RAGService] = None):
        self.settings = get_settings()
        self.rag_service = rag_service or RAGService()

    def fetch_url_text(self, url: str) -> str:
        """Fetch raw guideline text from a government URL."""
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "").lower()
            if "html" in content_type or "<html" in resp.text[:500].lower():
                return _strip_html(resp.text)
            return resp.text.strip()

    def _parse_with_gemini(
        self,
        text: str,
        source_url: str,
        scheme_id_hint: Optional[str] = None,
    ) -> Optional[ParsedSchemePayload]:
        if not self.settings.gemini_configured:
            return None
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            llm = ChatGoogleGenerativeAI(
                model=self.settings.GEMINI_MODEL,
                google_api_key=self.settings.normalized_gemini_key,
                temperature=0.1,
            ).with_structured_output(ParsedSchemePayload)

            prompt = (
                "Extract structured Indian government scheme details, deterministic inclusion/exclusion "
                "rules, and verified required documents ONLY from the provided text. Do NOT invent thresholds.\n"
                f"Suggested scheme_id: {scheme_id_hint or 'AUTO_GENERATE'}\n"
                f"Official source_url: {source_url}\n\n"
                f"SOURCE TEXT:\n{text[:12000]}"
            )
            return llm.invoke(prompt)
        except Exception as exc:
            logger.warning("Gemini structured scheme parsing failed, using heuristic fallback: %s", exc)
            return None

    @staticmethod
    def _heuristic_parse(
        text: str,
        source_url: str,
        scheme_id_hint: Optional[str] = None,
        category_hint: Optional[str] = None,
        gov_level_hint: Optional[str] = None,
        state_hint: Optional[str] = None,
    ) -> ParsedSchemePayload:
        """Deterministic heuristic parser when Gemini API key is unconfigured."""
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        title = lines[0][:140] if lines else "Newly Ingested Government Scheme"
        if title.lower().startswith("scheme name:"):
            title = title.split(":", 1)[1].strip()

        slug = re.sub(r"[^A-Z0-9]+", "_", title.upper()).strip("_")[:48]
        scheme_id = (scheme_id_hint or slug or "NEW_SCHEME").upper()

        lower = text.lower()
        inclusion_rules: List[ParsedRuleCondition] = []
        exclusion_rules: List[ParsedRuleCondition] = []

        # Extract income limit (e.g. "income up to Rs 3,00,000" or "3 lakh")
        lakh_match = re.search(r"income[^.\n]{0,40}?(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)", lower)
        if lakh_match:
            cap = float(lakh_match.group(1)) * 100000.0
            inclusion_rules.append(
                ParsedRuleCondition(
                    field="annual_income",
                    operator="lte",
                    value=cap,
                    description=f"Annual family income must not exceed ₹{int(cap):,}",
                    description_hi=f"वार्षिक पारिवारिक आय ₹{int(cap):,} से अधिक नहीं होनी चाहिए",
                )
            )

        # Extract age range (e.g. "age 18 to 60" or "between 18 and 40")
        age_between = re.search(r"age[^.\n]{0,30}?(?:between\s+)?(\d{1,2})\s*(?:to|and|-)\s*(\d{1,2})", lower)
        if age_between:
            a1, a2 = int(age_between.group(1)), int(age_between.group(2))
            inclusion_rules.append(
                ParsedRuleCondition(
                    field="age",
                    operator="between",
                    value=[min(a1, a2), max(a1, a2)],
                    description=f"Applicant age must be between {min(a1, a2)} and {max(a1, a2)} years",
                    description_hi=f"आवेदक की आयु {min(a1, a2)} से {max(a1, a2)} वर्ष के बीच होनी चाहिए",
                )
            )
        else:
            age_min = re.search(r"(?:minimum age|aged at least|age >=?)\s*(\d{1,2})", lower)
            if age_min:
                val = int(age_min.group(1))
                inclusion_rules.append(
                    ParsedRuleCondition(
                        field="age",
                        operator="gte",
                        value=val,
                        description=f"Applicant must be at least {val} years old",
                        description_hi=f"आवेदक की आयु कम से कम {val} वर्ष होनी चाहिए",
                    )
                )

        if "farmer" in lower or "kisan" in lower:
            inclusion_rules.append(
                ParsedRuleCondition(
                    field="occupation",
                    operator="in",
                    value=["farmer", "agriculture"],
                    description="Primary occupation is farming / agriculture",
                    description_hi="मुख्य व्यवसाय खेती / कृषि है",
                )
            )
        elif "student" in lower or "scholarship" in lower:
            inclusion_rules.append(
                ParsedRuleCondition(
                    field="occupation",
                    operator="eq",
                    value="student",
                    description="Applicant is a student",
                    description_hi="आवेदक छात्र/छात्रा है",
                )
            )

        if "income tax payer" in lower and ("not eligible" in lower or "excluded" in lower):
            exclusion_rules.append(
                ParsedRuleCondition(
                    field="is_income_tax_payer",
                    operator="eq",
                    value=True,
                    description="Excluded: Income tax payers are not eligible",
                    description_hi="अपवर्जित: आयकर दाता पात्र नहीं हैं",
                )
            )

        doc_candidates = [
            ("Aadhaar Card", "आधार कार्ड", "Mandatory identity verification document.", "aadhaar"),
            ("Income Certificate", "आय प्रमाण पत्र", "Proof of annual household income.", "income certificate"),
            ("Bank Account Passbook", "बैंक खाता पासबुक", "Bank account details for DBT transfer.", "bank account"),
            ("Land Ownership Records", "भूमि स्वामित्व दस्तावेज़", "Proof of agricultural landholding.", "land"),
            ("Ration Card", "राशन कार्ड", "Household family identity document.", "ration card"),
        ]
        docs: List[ParsedRequiredDocument] = []
        for d_en, d_hi, d_desc, kw in doc_candidates:
            if kw in lower:
                docs.append(
                    ParsedRequiredDocument(
                        document_name=d_en,
                        document_name_hi=d_hi,
                        description=d_desc,
                        is_mandatory=True,
                    )
                )
        if not docs:
            docs.append(
                ParsedRequiredDocument(
                    document_name="Aadhaar Card",
                    document_name_hi="आधार कार्ड",
                    description="Standard identity verification document.",
                    is_mandatory=True,
                )
            )

        detected_cat = category_hint or (
            "Agriculture" if "farmer" in lower or "kisan" in lower
            else "Education" if "scholarship" in lower or "student" in lower
            else "Healthcare" if "health" in lower or "hospital" in lower
            else "Housing" if "housing" in lower or "awas" in lower
            else "Social Security"
        )

        short_desc = text[:240].replace("\n", " ").strip()
        return ParsedSchemePayload(
            scheme_id=scheme_id,
            name=title,
            name_hi=title,
            short_description=short_desc,
            short_description_hi=short_desc,
            description=text[:1500].strip(),
            description_hi=text[:1500].strip(),
            department="Verified Government Department",
            government_level=gov_level_hint or "Central",
            state_name=state_hint or "All India",
            category=detected_cat,
            benefit_type="Financial Assistance",
            target_beneficiaries="Eligible Citizens",
            benefits=short_desc,
            benefits_hi=short_desc,
            eligibility_summary="; ".join(r.description for r in inclusion_rules) or "See official portal guidelines",
            eligibility_summary_hi="; ".join(r.description_hi or r.description for r in inclusion_rules) or "आधिकारिक पोर्टल देखें",
            exclusion_summary=[r.description for r in exclusion_rules],
            application_process=[f"Apply via official portal: {source_url}"],
            important_dates="Check official portal for active dates",
            official_url=source_url,
            inclusion_rules=inclusion_rules,
            exclusion_rules=exclusion_rules,
            required_documents=docs,
        )

    def ingest(
        self,
        db: Session,
        source_url: Optional[str] = None,
        raw_text: Optional[str] = None,
        scheme_id: Optional[str] = None,
        category: Optional[str] = None,
        government_level: Optional[str] = None,
        state_name: Optional[str] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        """Parse scheme guidelines, persist to SQL, and index chunks into ChromaDB."""
        effective_url = (source_url or "https://www.myscheme.gov.in").strip()
        text = (raw_text or "").strip()
        if not text and source_url:
            text = self.fetch_url_text(source_url)
        if not text or len(text) < 20:
            raise ValueError("Provide either valid raw_text (>=20 chars) or a reachable source_url.")

        parsed = self._parse_with_gemini(text, effective_url, scheme_id_hint=scheme_id)
        parser_mode = "gemini_structured"
        verification_status = "AI_PARSED_NEEDS_REVIEW"
        if parsed is None:
            parsed = self._heuristic_parse(
                text=text,
                source_url=effective_url,
                scheme_id_hint=scheme_id,
                category_hint=category,
                gov_level_hint=government_level,
                state_hint=state_name,
            )
            parser_mode = "heuristic_fallback"

        final_id = (scheme_id or parsed.scheme_id).upper().strip()
        now = datetime.now(timezone.utc)

        rule_def = {
            "inclusion": {
                "logic": "AND",
                "conditions": [r.model_dump() for r in parsed.inclusion_rules],
            },
            "exclusion": [r.model_dump() for r in parsed.exclusion_rules],
        }

        existing = db.query(Scheme).filter(Scheme.id == final_id).first()
        if existing:
            existing.name = parsed.name
            existing.name_hi = parsed.name_hi or parsed.name
            existing.short_description = parsed.short_description
            existing.short_description_hi = parsed.short_description_hi or parsed.short_description
            existing.description = parsed.description
            existing.description_hi = parsed.description_hi or parsed.description
            existing.department = parsed.department
            existing.government_level = government_level or parsed.government_level
            existing.state_name = state_name or parsed.state_name
            existing.category = category or parsed.category
            existing.benefit_type = parsed.benefit_type
            existing.target_beneficiaries = parsed.target_beneficiaries
            existing.benefits = parsed.benefits
            existing.benefits_hi = parsed.benefits_hi or parsed.benefits
            existing.eligibility_summary = parsed.eligibility_summary
            existing.eligibility_summary_hi = parsed.eligibility_summary_hi or parsed.eligibility_summary
            existing.exclusion_summary = parsed.exclusion_summary
            existing.application_process = parsed.application_process or [f"Visit {effective_url}"]
            existing.important_dates = parsed.important_dates
            existing.official_url = parsed.official_url or effective_url
            existing.last_verified_at = now
            if existing.eligibility_rule:
                existing.eligibility_rule.rule_definition = rule_def
                existing.eligibility_rule.rule_source = effective_url
                existing.eligibility_rule.verification_status = verification_status
                existing.eligibility_rule.last_verified_at = now
            else:
                db.add(
                    EligibilityRule(
                        scheme_id=final_id,
                        rule_definition=rule_def,
                        rule_source=effective_url,
                        verification_status=verification_status,
                        last_verified_at=now,
                    )
                )
            db.query(RequiredDocument).filter(RequiredDocument.scheme_id == final_id).delete()
        else:
            scheme = Scheme(
                id=final_id,
                name=parsed.name,
                name_hi=parsed.name_hi or parsed.name,
                short_description=parsed.short_description,
                short_description_hi=parsed.short_description_hi or parsed.short_description,
                description=parsed.description,
                description_hi=parsed.description_hi or parsed.description,
                department=parsed.department,
                government_level=government_level or parsed.government_level,
                state_name=state_name or parsed.state_name,
                category=category or parsed.category,
                benefit_type=parsed.benefit_type,
                target_beneficiaries=parsed.target_beneficiaries,
                benefits=parsed.benefits,
                benefits_hi=parsed.benefits_hi or parsed.benefits,
                eligibility_summary=parsed.eligibility_summary,
                eligibility_summary_hi=parsed.eligibility_summary_hi or parsed.eligibility_summary,
                exclusion_summary=parsed.exclusion_summary,
                application_process=parsed.application_process or [f"Visit {effective_url}"],
                important_dates=parsed.important_dates,
                official_url=parsed.official_url or effective_url,
                status="active",
                is_featured=False,
                last_verified_at=now,
            )
            db.add(scheme)
            db.flush()
            db.add(
                EligibilityRule(
                    scheme_id=final_id,
                    rule_definition=rule_def,
                    rule_source=effective_url,
                    verification_status=verification_status,
                    last_verified_at=now,
                )
            )

        for doc in parsed.required_documents:
            db.add(
                RequiredDocument(
                    scheme_id=final_id,
                    document_name=doc.document_name,
                    document_name_hi=doc.document_name_hi or doc.document_name,
                    description=doc.description,
                    is_mandatory=doc.is_mandatory,
                    condition_note=doc.condition_note,
                )
            )
        db.commit()

        rag_res = self.rag_service.ingest_text(
            db=db,
            content=f"{parsed.name}\n\n{text}",
            document_name=f"{parsed.name} Guidelines",
            source_url=effective_url,
            scheme_id=final_id,
            language=language,
        )

        return {
            "scheme_id": final_id,
            "name": parsed.name,
            "verification_status": verification_status,
            "rules_count": len(parsed.inclusion_rules) + len(parsed.exclusion_rules),
            "documents_count": len(parsed.required_documents),
            "chunks_indexed": rag_res.get("chunk_count", 0),
            "parser_mode": parser_mode,
            "message": f"Ingested scheme '{final_id}' ({parser_mode}) into SQL and ChromaDB.",
        }
