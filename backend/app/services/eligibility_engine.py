"""Deterministic Rule-Based Eligibility Reasoning Engine.

This service evaluates citizen profile data against structured scheme rules
stored in PostgreSQL. Decisions (ELIGIBLE, POTENTIALLY_ELIGIBLE, NOT_ELIGIBLE)
are strictly deterministic and never overridden by an LLM.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class EvalOutcome(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


DISCLAIMER_EN = (
    "Preliminary eligibility assessment only. Final approval is subject to "
    "official document verification and government portal confirmation."
)
DISCLAIMER_HI = (
    "यह केवल प्रारंभिक पात्रता आकलन है। अंतिम स्वीकृति आधिकारिक दस्तावेज़ "
    "सत्यापन और सरकारी पोर्टल की पुष्टि के अधीन है।"
)

OPERATOR_ALIASES = {
    ">": "gt",
    "gt": "gt",
    "<": "lt",
    "lt": "lt",
    ">=": "gte",
    "gte": "gte",
    "<=": "lte",
    "lte": "lte",
    "==": "eq",
    "=": "eq",
    "eq": "eq",
    "!=": "neq",
    "neq": "neq",
    "in": "in",
    "not_in": "not_in",
    "between": "between",
}


@dataclass
class EngineResult:
    scheme_id: str
    scheme_name: str
    scheme_name_hi: str
    status: str  # ELIGIBLE | POTENTIALLY_ELIGIBLE | NEEDS_VERIFICATION | NOT_ELIGIBLE
    conditions_passed: List[str] = field(default_factory=list)
    conditions_failed: List[str] = field(default_factory=list)
    missing_information: List[str] = field(default_factory=list)
    missing_count: int = 0
    exclusions_triggered: List[str] = field(default_factory=list)
    recommended_action: str = "Verify"
    verification_reason: Optional[str] = None
    verification_portal: Optional[str] = None
    explanation: str = ""
    disclaimer: str = DISCLAIMER_EN


def _normalize_value(value: Any) -> Any:
    """Normalize strings for case-insensitive matching while preserving bool/numbers."""
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _is_missing(value: Any) -> bool:
    """Determine if a profile field value should be treated as missing."""
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


class EligibilityEngine:
    """Pure-Python deterministic rule evaluator supporting nested AND/OR/NOT logic."""

    def evaluate_leaf(
        self,
        rule: Dict[str, Any],
        profile: Dict[str, Any],
        language: str = "en",
    ) -> Tuple[EvalOutcome, str]:
        """Evaluate a single leaf condition against the user profile."""
        field_name = rule.get("field")
        raw_op = str(rule.get("operator", "eq")).strip().lower()
        op = OPERATOR_ALIASES.get(raw_op, raw_op)
        expected = rule.get("value")
        desc = (
            rule.get("description_hi") or rule.get("description")
            if language == "hi"
            else rule.get("description")
        ) or f"{field_name} {op} {expected}"
        missing_prompt = (
            rule.get("missing_prompt_hi") or rule.get("missing_prompt")
            if language == "hi"
            else rule.get("missing_prompt")
        ) or desc

        if not field_name:
            return EvalOutcome.UNKNOWN, missing_prompt

        actual = profile.get(field_name)
        if _is_missing(actual):
            return EvalOutcome.UNKNOWN, missing_prompt

        clarification_values = rule.get("clarification_values") or []
        if clarification_values:
            norm_clar = [_normalize_value(v) for v in clarification_values]
            if _normalize_value(actual) in norm_clar:
                clar_prompt = (
                    (
                        rule.get("clarification_prompt_hi")
                        or rule.get("clarification_prompt")
                        if language == "hi"
                        else rule.get("clarification_prompt")
                    )
                    or missing_prompt
                )
                return EvalOutcome.UNKNOWN, clar_prompt

        try:
            if op in ("gt", "lt", "gte", "lte", "between") and isinstance(actual, bool):
                return EvalOutcome.UNKNOWN, missing_prompt
            if op == "gt":
                passed = float(actual) > float(expected)
            elif op == "lt":
                passed = float(actual) < float(expected)
            elif op == "gte":
                passed = float(actual) >= float(expected)
            elif op == "lte":
                passed = float(actual) <= float(expected)
            elif op == "eq":
                passed = _normalize_value(actual) == _normalize_value(expected)
            elif op == "neq":
                passed = _normalize_value(actual) != _normalize_value(expected)
            elif op == "in":
                if not isinstance(expected, (list, tuple, set)):
                    expected_list = [expected]
                else:
                    expected_list = list(expected)
                norm_actual = _normalize_value(actual)
                norm_expected = [_normalize_value(v) for v in expected_list]
                if isinstance(actual, list):
                    passed = any(_normalize_value(item) in norm_expected for item in actual)
                else:
                    passed = norm_actual in norm_expected
            elif op == "not_in":
                if not isinstance(expected, (list, tuple, set)):
                    expected_list = [expected]
                else:
                    expected_list = list(expected)
                norm_actual = _normalize_value(actual)
                norm_expected = [_normalize_value(v) for v in expected_list]
                passed = norm_actual not in norm_expected
            elif op == "between":
                if not isinstance(expected, (list, tuple)) or len(expected) != 2:
                    return EvalOutcome.UNKNOWN, missing_prompt
                low, high = float(expected[0]), float(expected[1])
                passed = low <= float(actual) <= high
            else:
                return EvalOutcome.UNKNOWN, missing_prompt
        except (TypeError, ValueError):
            return EvalOutcome.UNKNOWN, missing_prompt

        return (EvalOutcome.PASS if passed else EvalOutcome.FAIL), desc

    def evaluate_node(
        self,
        node: Dict[str, Any],
        profile: Dict[str, Any],
        language: str = "en",
        passed_list: Optional[List[str]] = None,
        failed_list: Optional[List[str]] = None,
        missing_list: Optional[List[str]] = None,
        record_details: bool = True,
    ) -> EvalOutcome:
        """Recursively evaluate a rule tree node (AND, OR, NOT, or leaf condition)."""
        passed_list = passed_list if passed_list is not None else []
        failed_list = failed_list if failed_list is not None else []
        missing_list = missing_list if missing_list is not None else []

        # Optional conditional applicability check (`relevant_when`)
        relevant_when = node.get("relevant_when")
        if relevant_when is not None:
            rel_outcome = self.evaluate_node(
                relevant_when, profile, language=language, record_details=False
            )
            if rel_outcome == EvalOutcome.FAIL:
                return EvalOutcome.NOT_APPLICABLE
            if rel_outcome == EvalOutcome.UNKNOWN:
                # We don't know if this conditional branch applies; surface missing prompt if specified
                desc = (
                    node.get("missing_prompt_hi") or node.get("missing_prompt")
                    if language == "hi"
                    else node.get("missing_prompt") or node.get("description")
                )
                if record_details and desc and desc not in missing_list:
                    missing_list.append(desc)
                return EvalOutcome.UNKNOWN

        logic = (node.get("logic") or node.get("type") or "").upper()
        children = node.get("conditions") or node.get("rules")

        if logic in ("AND", "ALL") or (children is not None and not logic):
            child_outcomes: List[EvalOutcome] = []
            for child in children or []:
                outcome = self.evaluate_node(
                    child,
                    profile,
                    language=language,
                    passed_list=passed_list,
                    failed_list=failed_list,
                    missing_list=missing_list,
                    record_details=record_details,
                )
                if outcome != EvalOutcome.NOT_APPLICABLE:
                    child_outcomes.append(outcome)

            if not child_outcomes:
                return EvalOutcome.PASS
            if EvalOutcome.FAIL in child_outcomes:
                return EvalOutcome.FAIL
            if EvalOutcome.UNKNOWN in child_outcomes:
                return EvalOutcome.UNKNOWN
            return EvalOutcome.PASS

        if logic in ("OR", "ANY"):
            local_passed: List[str] = []
            local_failed: List[str] = []
            local_missing: List[str] = []
            child_outcomes = []
            for child in children or []:
                outcome = self.evaluate_node(
                    child,
                    profile,
                    language=language,
                    passed_list=local_passed,
                    failed_list=local_failed,
                    missing_list=local_missing,
                    record_details=True,
                )
                if outcome != EvalOutcome.NOT_APPLICABLE:
                    child_outcomes.append(outcome)

            group_desc = (
                node.get("description_hi") or node.get("description")
                if language == "hi"
                else node.get("description")
            )
            if not child_outcomes:
                return EvalOutcome.PASS
            if EvalOutcome.PASS in child_outcomes:
                if record_details:
                    for item in local_passed:
                        if item not in passed_list:
                            passed_list.append(item)
                return EvalOutcome.PASS
            if EvalOutcome.UNKNOWN in child_outcomes:
                if record_details:
                    if group_desc and group_desc not in missing_list:
                        missing_list.append(group_desc)
                    else:
                        for item in local_missing:
                            if item not in missing_list:
                                missing_list.append(item)
                return EvalOutcome.UNKNOWN
            if record_details:
                if group_desc and group_desc not in failed_list:
                    failed_list.append(group_desc)
                else:
                    for item in local_failed:
                        if item not in failed_list:
                            failed_list.append(item)
            return EvalOutcome.FAIL

        if logic == "NOT":
            target = node.get("condition") or (children[0] if children else None)
            if not target:
                return EvalOutcome.UNKNOWN
            sub_outcome = self.evaluate_node(
                target, profile, language=language, record_details=False
            )
            desc = (
                node.get("description_hi") or node.get("description")
                if language == "hi"
                else node.get("description")
            ) or "Negated condition"
            if sub_outcome == EvalOutcome.PASS:
                if record_details and desc not in failed_list:
                    failed_list.append(desc)
                return EvalOutcome.FAIL
            if sub_outcome == EvalOutcome.FAIL:
                if record_details and desc not in passed_list:
                    passed_list.append(desc)
                return EvalOutcome.PASS
            if sub_outcome == EvalOutcome.NOT_APPLICABLE:
                return EvalOutcome.NOT_APPLICABLE
            if record_details and desc not in missing_list:
                missing_list.append(desc)
            return EvalOutcome.UNKNOWN

        # Leaf condition
        outcome, msg = self.evaluate_leaf(node, profile, language=language)
        if record_details:
            if outcome == EvalOutcome.PASS and msg not in passed_list:
                passed_list.append(msg)
            elif outcome == EvalOutcome.FAIL and msg not in failed_list:
                failed_list.append(msg)
            elif outcome == EvalOutcome.UNKNOWN and msg not in missing_list:
                missing_list.append(msg)
        return outcome

    def evaluate_scheme(
        self,
        scheme_id: str,
        scheme_name: str,
        scheme_name_hi: str,
        rule_definition: Dict[str, Any],
        profile: Dict[str, Any],
        language: str = "en",
    ) -> EngineResult:
        """Evaluate full scheme rule definition (inclusion + hard exclusions) against a profile."""
        passed: List[str] = []
        failed: List[str] = []
        missing: List[str] = []
        exclusions_triggered: List[str] = []

        # Support both `{"rules": [...]}` shorthand and `{"inclusion": {...}, "exclusion": [...]}`
        if "inclusion" in rule_definition:
            inclusion_node = rule_definition["inclusion"]
        elif "rules" in rule_definition:
            inclusion_node = {"logic": "AND", "conditions": rule_definition["rules"]}
        else:
            inclusion_node = rule_definition

        inclusion_outcome = self.evaluate_node(
            inclusion_node,
            profile,
            language=language,
            passed_list=passed,
            failed_list=failed,
            missing_list=missing,
            record_details=True,
        )

        # Evaluate hard exclusion rules separately
        exclusion_rules = rule_definition.get("exclusion") or []
        exclusion_unknown = False
        for ex_rule in exclusion_rules:
            ex_desc = (
                ex_rule.get("description_hi") or ex_rule.get("description")
                if language == "hi"
                else ex_rule.get("description")
            ) or "Exclusion criterion"
            ex_missing_prompt = (
                ex_rule.get("missing_prompt_hi") or ex_rule.get("missing_prompt")
                if language == "hi"
                else ex_rule.get("missing_prompt")
            ) or ex_desc
            ex_outcome = self.evaluate_node(
                ex_rule, profile, language=language, record_details=False
            )
            if ex_outcome == EvalOutcome.PASS:
                # Exclusion condition holds -> user is excluded!
                exclusions_triggered.append(ex_desc)
            elif ex_outcome == EvalOutcome.UNKNOWN:
                exclusion_unknown = True
                if ex_missing_prompt not in missing:
                    missing.append(ex_missing_prompt)
            elif ex_outcome == EvalOutcome.FAIL:
                # Exclusion does not apply -> positive confirmation
                pass_label = (
                    ex_rule.get("not_excluded_label_hi")
                    or ex_rule.get("not_excluded_label")
                    if language == "hi"
                    else ex_rule.get("not_excluded_label")
                )
                if pass_label and pass_label not in passed:
                    passed.append(pass_label)

        # Optional official verification / database lookup rule (`verification`)
        verification_cfg = rule_definition.get("verification") or {}
        verification_reason: Optional[str] = None
        verification_portal: Optional[str] = verification_cfg.get("portal_url")
        has_any_profile_input = any(not _is_missing(v) for v in profile.values())

        skip_verification = False
        if verification_cfg.get("skip_when"):
            skip_outcome = self.evaluate_node(
                verification_cfg["skip_when"], profile, language=language, record_details=False
            )
            if skip_outcome == EvalOutcome.PASS:
                skip_verification = True

        # Check eKYC / registration field if configured inside verification block
        ekyc_pending = False
        ekyc_field = verification_cfg.get("completed_when_eq_field")
        ekyc_expected = verification_cfg.get("completed_when_eq_value")
        if ekyc_field:
            ekyc_val = profile.get(ekyc_field)
            if not _is_missing(ekyc_val) and _normalize_value(ekyc_val) != _normalize_value(ekyc_expected):
                ekyc_pending = True

        # Determine overall deterministic 4-status classification
        if exclusions_triggered or inclusion_outcome == EvalOutcome.FAIL:
            status = "NOT_ELIGIBLE"
            recommended_action = "Excluded"
        elif (
            has_any_profile_input
            and not skip_verification
            and verification_cfg.get("on_unknown_with_profile")
            and (inclusion_outcome == EvalOutcome.UNKNOWN or exclusion_unknown)
        ):
            status = "NEEDS_VERIFICATION"
            recommended_action = "Verify"
            verification_reason = (
                verification_cfg.get("reason_hi") or verification_cfg.get("reason")
                if language == "hi"
                else verification_cfg.get("reason")
            )
            if verification_reason and verification_reason not in missing:
                missing.append(verification_reason)
        elif inclusion_outcome == EvalOutcome.UNKNOWN or exclusion_unknown:
            status = "POTENTIALLY_ELIGIBLE"
            recommended_action = "Conditional" if scheme_id == "PMAY_GRAMIN" else "Investigate"
        elif not skip_verification and (verification_cfg.get("required") or ekyc_pending):
            status = "NEEDS_VERIFICATION"
            recommended_action = "Verify"
            verification_reason = (
                verification_cfg.get("reason_hi") or verification_cfg.get("reason")
                if language == "hi"
                else verification_cfg.get("reason")
            )
            if verification_reason and verification_reason not in missing:
                missing.append(verification_reason)
        else:
            status = "ELIGIBLE"
            recommended_action = "Apply"

        from app.services.translation_service import get_disclaimer, normalize_lang

        norm_lang = normalize_lang(language)
        missing_count = len(missing)
        explanation = self._build_explanation(
            scheme_name=scheme_name_hi if norm_lang == "hi" else scheme_name,
            status=status,
            passed=passed,
            failed=failed,
            missing=missing,
            exclusions=exclusions_triggered,
            verification_reason=verification_reason,
            verification_portal=verification_portal,
            language=norm_lang,
        )

        return EngineResult(
            scheme_id=scheme_id,
            scheme_name=scheme_name,
            scheme_name_hi=scheme_name_hi,
            status=status,
            conditions_passed=passed,
            conditions_failed=failed,
            missing_information=missing,
            missing_count=missing_count,
            exclusions_triggered=exclusions_triggered,
            recommended_action=recommended_action,
            verification_reason=verification_reason,
            verification_portal=verification_portal,
            explanation=explanation,
            disclaimer=get_disclaimer(norm_lang),
        )

    @staticmethod
    def _build_explanation(
        scheme_name: str,
        status: str,
        passed: List[str],
        failed: List[str],
        missing: List[str],
        exclusions: List[str],
        verification_reason: Optional[str] = None,
        verification_portal: Optional[str] = None,
        language: str = "en",
    ) -> str:
        """Generate a deterministic, human-readable explanation in English or Hindi."""
        if language == "hi":
            if status == "ELIGIBLE":
                return (
                    f"आप {scheme_name} के लिए सभी जांची गई पात्रता शर्तों को पूरा करते हैं "
                    f"({len(passed)} शर्तें पूर्ण) और कोई बहिष्करण लागू नहीं होता। "
                    f"आधिकारिक पोर्टल पर दस्तावेज़ सत्यापन के बाद आवेदन करें।"
                )
            if status == "NEEDS_VERIFICATION":
                portal_note = f" ({verification_portal})" if verification_portal else ""
                reason_note = verification_reason or "आधिकारिक सरकारी डेटाबेस / eKYC सत्यापन आवश्यक है।"
                return f"{scheme_name} के लिए आधिकारिक सत्यापन आवश्यक है{portal_note}: {reason_note}"
            if status == "POTENTIALLY_ELIGIBLE":
                return (
                    f"आप उपलब्ध जानकारी के आधार पर {scheme_name} के लिए संभावित रूप से पात्र दिखते हैं, "
                    f"लेकिन अंतिम पुष्टि के लिए {len(missing)} अतिरिक्त जानकारी आवश्यक है।"
                )
            reasons = len(failed) + len(exclusions)
            return (
                f"वर्तमान प्रोफ़ाइल के आधार पर आप {scheme_name} के लिए पात्र नहीं हैं "
                f"({reasons} शर्त/बहिष्करण मानदंड पूरे नहीं हुए)।"
            )

        if status == "ELIGIBLE":
            return (
                f"You satisfy all verified eligibility conditions for {scheme_name} "
                f"({len(passed)} criteria met) with no exclusion criteria triggered. "
                f"Proceed with official document verification on the government portal."
            )
        if status == "NEEDS_VERIFICATION":
            portal_note = f" ({verification_portal})" if verification_portal else ""
            reason_note = verification_reason or "Official government database lookup or eKYC confirmation is required."
            return f"Official government verification required for {scheme_name}{portal_note}: {reason_note}"
        if status == "POTENTIALLY_ELIGIBLE":
            return (
                f"You appear potentially eligible for {scheme_name} based on the information provided, "
                f"with {len(missing)} additional detail(s) needed for complete evaluation."
            )
        reasons = len(failed) + len(exclusions)
        return (
            f"Based on your current profile, you do not meet the eligibility criteria for {scheme_name} "
            f"({reasons} condition(s) or exclusion rule(s) not satisfied)."
        )


def compute_profile_completion(profile_dict: Dict[str, Any]) -> int:
    """Compute percentage completion across core citizen profile attributes."""
    core_fields = [
        "age",
        "annual_income",
        "state",
        "occupation",
        "employment_status",
        "education",
        "gender",
        "social_category",
        "marital_status",
        "land_ownership",
    ]
    filled = sum(1 for key in core_fields if not _is_missing(profile_dict.get(key)))
    return int(round((filled / len(core_fields)) * 100))
