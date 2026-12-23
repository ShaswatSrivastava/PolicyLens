"""Google Gemini LLM integration via LangChain with graceful deterministic fallback."""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from app.ai.prompts import (
    SYSTEM_PROMPT_ELIGIBILITY_EXPLAINER,
    SYSTEM_PROMPT_RAG_ASSISTANT,
)
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class GeminiService:
    """Handles Gemini LLM calls via LangChain `ChatGoogleGenerativeAI` with model fallback."""

    def __init__(self):
        self.settings = get_settings()
        self.last_error: Optional[str] = None
        self.active_model: Optional[str] = None

    @staticmethod
    def _sanitize_error(exc: Exception) -> str:
        msg = re.sub(r"AIza[0-9A-Za-z_-]+", "[REDACTED]", str(exc))
        return " ".join(msg.split())[:180]

    @staticmethod
    def _extract_text_content(raw_content: Any) -> str:
        """Extract clean plain text from string or LangChain/Gemini multi-block content lists."""
        if isinstance(raw_content, str):
            return raw_content.strip()
        if isinstance(raw_content, list):
            parts: List[str] = []
            for block in raw_content:
                if isinstance(block, str):
                    if block.strip():
                        parts.append(block.strip())
                elif isinstance(block, dict):
                    if (block.get("type") or "").lower() == "thinking":
                        continue
                    text_val = block.get("text")
                    if isinstance(text_val, str) and text_val.strip():
                        parts.append(text_val.strip())
            return "\n\n".join(parts).strip()
        return str(raw_content or "").strip()

    def _candidate_models(self) -> List[str]:
        candidates = [
            (self.settings.GEMINI_MODEL or "").strip(),
            "gemini-3.5-flash-lite",
            "gemini-3.6-flash",
            "gemini-3.8-flash",
            "gemini-helium",
            "gemini-2.5-flash",
        ]
        seen = []
        for m in candidates:
            if m and m not in seen:
                seen.append(m)
        return seen

    def _get_llm(self, model_name: Optional[str] = None):
        if not self.settings.gemini_configured:
            return None
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            chosen = model_name or self.settings.GEMINI_MODEL
            return ChatGoogleGenerativeAI(
                model=chosen,
                google_api_key=self.settings.normalized_gemini_key,
                temperature=0.2,
                max_output_tokens=2048,
            )
        except Exception as exc:
            self.last_error = self._sanitize_error(exc)
            logger.warning("Failed to initialize ChatGoogleGenerativeAI (%s): %s", model_name, self.last_error)
            return None

    def generate_grounded_answer(
        self,
        query: str,
        language: str,
        intent: str,
        retrieved_docs: List[Dict[str, Any]],
        scheme_summaries: List[Dict[str, Any]],
        eligibility_results: List[Dict[str, Any]],
        history: Optional[List[Dict[str, str]]] = None,
        other_opportunities: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[str, str]:
        """Generate a grounded answer using Gemini, or deterministic RAG fallback if unconfigured.

        Returns:
            Tuple of (answer_text, ai_mode) where ai_mode is
            'gemini_rag' or 'deterministic_rag_fallback'.
        """
        lang_names = {
            "en": "English",
            "hi": "Hindi",
            "bn": "Bengali",
            "te": "Telugu",
            "mr": "Marathi",
            "ta": "Tamil",
            "gu": "Gujarati",
            "kn": "Kannada",
            "ml": "Malayalam",
            "pa": "Punjabi",
            "or": "Odia",
            "as": "Assamese",
            "ur": "Urdu",
        }
        lang_name = lang_names.get(language, "English")
        self.last_error = None
        self.active_model = None

        context_blocks: List[str] = []
        if eligibility_results:
            context_blocks.append("=== DETERMINISTIC ELIGIBILITY ENGINE RESULTS ===")
            for res in eligibility_results:
                context_blocks.append(
                    f"Scheme: {res['scheme_name']} | Status: {res['status']}\n"
                    f"Passed: {res['conditions_passed']}\n"
                    f"Failed: {res['conditions_failed']}\n"
                    f"Exclusions: {res.get('exclusions_triggered', [])}\n"
                    f"Missing Info: {res['missing_information']}\n"
                    f"Official URL: {res['official_url']}"
                )

        if scheme_summaries:
            context_blocks.append("=== VERIFIED SCHEME DATABASE ENTRIES ===")
            for s in scheme_summaries:
                context_blocks.append(
                    f"[{s['id']}] {s['name']} | Category: {s['category']} | "
                    f"Benefits: {s['benefits']} | Eligibility: {s['eligibility_summary']} | "
                    f"Official URL: {s['official_url']}"
                )

        if retrieved_docs:
            context_blocks.append("=== RETRIEVED OFFICIAL KNOWLEDGE BASE CHUNKS ===")
            for idx, doc in enumerate(retrieved_docs, start=1):
                meta = doc.get("metadata", {})
                context_blocks.append(
                    f"[Source {idx}: {meta.get('document_name', 'Official Doc')} | "
                    f"Page {meta.get('page_number', 1)} | URL: {meta.get('source_url', '')}]\n"
                    f"{doc.get('text', '')}"
                )

        if not context_blocks:
            context_blocks.append("No matching verified scheme documents were found for this query.")

        if self.settings.gemini_configured:
            system_prompt = SYSTEM_PROMPT_RAG_ASSISTANT.format(
                language_name=lang_name, language_code=language
            )
            history_text = ""
            if history:
                recent = history[-4:]
                history_text = "Recent conversation:\n" + "\n".join(
                    f"{m['role'].upper()}: {m['message']}" for m in recent
                )
            user_prompt = (
                f"{history_text}\n\n"
                f"Detected Intent: {intent}\n"
                f"Citizen Query: {query}\n\n"
                + "\n\n".join(context_blocks)
            )
            errors: List[str] = []
            for candidate_model in self._candidate_models():
                llm = self._get_llm(candidate_model)
                if llm is None:
                    if self.last_error:
                        errors.append(f"{candidate_model}: {self.last_error}")
                    continue
                try:
                    response = llm.invoke(
                        [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
                    )
                    content = self._extract_text_content(response.content)
                    if content:
                        self.active_model = candidate_model
                        self.last_error = None
                        return content, "gemini_rag"
                except Exception as exc:
                    err_text = self._sanitize_error(exc)
                    errors.append(f"{candidate_model}: {err_text}")
                    logger.warning("Gemini invocation failed (%s): %s", candidate_model, err_text)

            # Direct google-genai SDK fallback in case LangChain wrapper encounters schema mismatch
            try:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=self.settings.normalized_gemini_key)
                for candidate_model in self._candidate_models()[:3]:
                    try:
                        resp = client.models.generate_content(
                            model=candidate_model,
                            contents=f"{system_prompt}\n\n{user_prompt}",
                            config=types.GenerateContentConfig(temperature=0.2, max_output_tokens=2048),
                        )
                        text = (getattr(resp, "text", None) or "").strip()
                        if text:
                            self.active_model = candidate_model
                            self.last_error = None
                            return text, "gemini_rag"
                    except Exception as sdk_exc:
                        err_text = self._sanitize_error(sdk_exc)
                        errors.append(f"sdk:{candidate_model}: {err_text}")
                        logger.warning("google-genai direct call failed (%s): %s", candidate_model, err_text)
            except Exception as init_exc:
                errors.append(f"google-genai: {self._sanitize_error(init_exc)}")

            if errors:
                self.last_error = " | ".join(errors[:2])[:260]

        # Deterministic RAG fallback when GEMINI_API_KEY is missing or all Gemini calls fail
        return (
            self._build_deterministic_fallback_reply(
                language=language,
                eligibility_results=eligibility_results,
                scheme_summaries=scheme_summaries,
                retrieved_docs=retrieved_docs,
                other_opportunities=other_opportunities or [],
                gemini_configured=self.settings.gemini_configured,
                gemini_error=self.last_error,
            ),
            "deterministic_rag_fallback",
        )

    def explain_eligibility(
        self,
        result_dict: Dict[str, Any],
        language: str = "en",
    ) -> Optional[str]:
        """Generate an optional natural-language Gemini explanation for an eligibility check."""
        llm = self._get_llm()
        if llm is None:
            return None
        lang_names = {
            "en": "English",
            "hi": "Hindi",
            "bn": "Bengali",
            "te": "Telugu",
            "mr": "Marathi",
            "ta": "Tamil",
            "gu": "Gujarati",
            "kn": "Kannada",
            "ml": "Malayalam",
            "pa": "Punjabi",
            "or": "Odia",
            "as": "Assamese",
            "ur": "Urdu",
        }
        lang_name = lang_names.get(language, "English")
        try:
            system_prompt = SYSTEM_PROMPT_ELIGIBILITY_EXPLAINER.format(
                status=result_dict["status"],
                language_name=lang_name,
                language_code=language,
            )
            prompt = (
                f"Scheme: {result_dict['scheme_name']}\n"
                f"Status: {result_dict['status']}\n"
                f"Passed conditions: {result_dict['conditions_passed']}\n"
                f"Failed conditions: {result_dict['conditions_failed']}\n"
                f"Exclusions triggered: {result_dict.get('exclusions_triggered', [])}\n"
                f"Missing information: {result_dict['missing_information']}\n"
                f"Official Portal: {result_dict['official_url']}"
            )
            resp = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=prompt)])
            return self._extract_text_content(resp.content) or None
        except Exception as exc:
            logger.warning("Gemini eligibility explanation failed: %s", exc)
            return None

    @staticmethod
    def _build_deterministic_fallback_reply(
        language: str,
        eligibility_results: List[Dict[str, Any]],
        scheme_summaries: List[Dict[str, Any]],
        retrieved_docs: List[Dict[str, Any]],
        other_opportunities: Optional[List[Dict[str, Any]]] = None,
        gemini_configured: bool = False,
        gemini_error: Optional[str] = None,
    ) -> str:
        """Build a transparent, sector-categorized, grounded answer when Gemini LLM is inactive/unavailable."""
        from app.services.translation_service import get_chat_preamble, get_status_label

        if not eligibility_results and not scheme_summaries and not retrieved_docs:
            if language == "hi":
                return (
                    "सत्यापित सरकारी योजना ज्ञान आधार में इस प्रश्न के लिए कोई सटीक जानकारी नहीं मिली। "
                    "कृपया योजना का नाम, अपना व्यवसाय या राज्य स्पष्ट लिखें या आधिकारिक पोर्टल (myscheme.gov.in) देखें।"
                )
            return (
                f"{get_chat_preamble(language)}\n\n"
                "No matching verified scheme information was found for your query in the knowledge base. "
                "Please specify a scheme name, occupation, or goal, or check the official portal."
            )

        ranked_elig = [r for r in eligibility_results if r.get("status") != "NOT_ELIGIBLE"] or eligibility_results

        # Group results by citizen intent sector cleanly
        sector_order = ["Agriculture", "Housing", "Healthcare", "Education", "Financial Security"]
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for r in ranked_elig[:6]:
            sec = r.get("intent_sector") or "Financial Security"
            grouped.setdefault(sec, []).append(r)

        lines: List[str] = []
        if language == "hi":
            lines.append("सत्यापित योजना डेटा और पात्रता नियम इंजन के आधार पर वर्गीकृत परिणाम:")
            for sec in [*sector_order, *[k for k in grouped if k not in sector_order]]:
                items = grouped.get(sec)
                if not items:
                    continue
                lines.append(f"\n### {sec}")
                for res in items:
                    passed = "; ".join(res.get("conditions_passed") or [])
                    missing_items = res.get("missing_information") or []
                    missing_count = len(missing_items)
                    ev_list = res.get("condition_evidence") or []
                    action = res.get("recommended_action") or res.get("status")
                    block = (
                        f"• **{res['scheme_name_hi']}** — स्थिति: `{res['status']}` ({action})\n"
                        f"  {res['explanation']}\n"
                    )
                    if passed:
                        block += f"  पूर्ण शर्तें: {passed}\n"
                    if missing_items:
                        block += f"  आवश्यक जानकारी ({missing_count}):\n" + "\n".join(
                            f"    - {m}" for m in missing_items
                        ) + "\n"
                    if ev_list:
                        ev = ev_list[0]
                        block += f"  प्रमाण: [{ev.get('document_name')} (p.{ev.get('page_number', 1)})]({ev.get('source_url')}) — \"{ev.get('quoted_passage')}\"\n"
                    block += f"  आधिकारिक लिंक: {res.get('verification_portal') or res['official_url']}"
                    lines.append(block)
            if other_opportunities:
                lines.append("\n### अन्य प्रासंगिक अवसर (कौशल एवं रोजगार)")
                for opp in other_opportunities[:3]:
                    lines.append(f"• **{opp['scheme_name_hi']}** (`{opp['status']}`) — {opp['official_url']}")
            if not ranked_elig and scheme_summaries:
                for s in scheme_summaries[:4]:
                    lines.append(
                        f"\n• **{s['name_hi']}** ({s['category']})\n"
                        f"  लाभ: {s['benefits_hi']}\n"
                        f"  पात्रता: {s['eligibility_summary_hi']}\n"
                        f"  आधिकारिक लिंक: {s['official_url']}"
                    )
            if gemini_configured:
                err_hint = f" ({gemini_error})" if gemini_error else ""
                lines.append(
                    f"\n\n*AI स्थिति: `GEMINI_API_KEY` कॉन्फ़िगर है, लेकिन Gemini API कॉल विफल रही{err_hint}; "
                    "इसलिए निश्चित नियम इंजन + सत्यापित ज्ञान आधार सक्रिय है। अंतिम पुष्टि आधिकारिक सरकारी पोर्टल से ही करें।*"
                )
            else:
                lines.append(
                    "\n\n*AI स्थिति: निश्चित नियम इंजन + सत्यापित ज्ञान आधार सक्रिय (`GEMINI_API_KEY` सेट नहीं है, इसलिए Gemini LLM उपलब्ध नहीं है)। "
                    "अंतिम पुष्टि आधिकारिक सरकारी पोर्टल से ही करें।*"
                )
        else:
            lines.append(get_chat_preamble(language))
            for sec in [*sector_order, *[k for k in grouped if k not in sector_order]]:
                items = grouped.get(sec)
                if not items:
                    continue
                lines.append(f"\n### {sec}")
                for res in items:
                    localized_status = get_status_label(language, res["status"])
                    passed = "; ".join(res.get("conditions_passed") or [])
                    missing_items = res.get("missing_information") or []
                    missing_count = len(missing_items)
                    ev_list = res.get("condition_evidence") or []
                    action = res.get("recommended_action") or ""
                    action_tag = f" • Action: {action}" if action else ""
                    block = (
                        f"• **{res['scheme_name']}** — {localized_status} (`{res['status']}`{action_tag})\n"
                        f"  {res['explanation']}\n"
                    )
                    if passed:
                        block += f"  Matched criteria: {passed}\n"
                    if missing_items:
                        block += f"  Missing / Verification conditions ({missing_count}):\n" + "\n".join(
                            f"    - {m}" for m in missing_items
                        ) + "\n"
                    if ev_list:
                        ev = ev_list[0]
                        block += (
                            f"  Evidence: [{ev.get('document_name', 'Official Reference')} "
                            f"(p.{ev.get('page_number', 1)})]({ev.get('source_url', res['official_url'])}) — "
                            f"\"{ev.get('quoted_passage', '')}\"\n"
                        )
                    block += f"  Official Portal: {res.get('verification_portal') or res['official_url']}"
                    lines.append(block)
            if other_opportunities:
                lines.append("\n### Other relevant opportunities (Employment & Skill Development)")
                for opp in other_opportunities[:3]:
                    lines.append(
                        f"• **{opp['scheme_name']}** (`{opp['status']}`) — {opp['explanation']} Official Portal: {opp['official_url']}"
                    )
            if not ranked_elig and scheme_summaries:
                for s in scheme_summaries[:4]:
                    lines.append(
                        f"\n• **{s['name']}** ({s['category']})\n"
                        f"  Benefits: {s['benefits']}\n"
                        f"  Eligibility: {s['eligibility_summary']}\n"
                        f"  Official Portal: {s['official_url']}"
                    )
            elif not eligibility_results and not scheme_summaries and retrieved_docs:
                for doc in retrieved_docs[:3]:
                    meta = doc.get("metadata", {})
                    lines.append(
                        f"\n• Source: **{meta.get('document_name', 'Official Document')}** ({meta.get('source_url', '')})\n"
                        f"  {doc.get('text', '')[:320]}..."
                    )
            if gemini_configured:
                err_hint = f" ({gemini_error})" if gemini_error else ""
                lines.append(
                    f"\n\n*AI Availability: `GEMINI_API_KEY` is configured, but Gemini API call failed{err_hint}; "
                    "Deterministic Rule Engine + Verified Knowledge Base fallback is active. Always confirm final eligibility on the official government portal.*"
                )
            else:
                lines.append(
                    "\n\n*AI Availability: Deterministic Rule Engine + Verified Knowledge Base active (`GEMINI_API_KEY` is not configured; Gemini LLM reasoning is unavailable). "
                    "Always confirm final eligibility on the official government portal.*"
                )
        return "\n".join(lines)
