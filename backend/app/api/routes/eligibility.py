"""Deterministic eligibility checking and history endpoints."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_user_optional
from app.database.connection import get_db
from app.models.eligibility import EligibilityCheckHistory
from app.models.scheme import Scheme
from app.models.user import User
from app.schemas.eligibility import (
    EligibilityCheckRequest,
    EligibilityCheckResponse,
    EligibilityHistoryOut,
    SchemeEligibilityResult,
)
from app.schemas.scheme import RequiredDocumentOut
from app.services.eligibility_engine import EligibilityEngine
from app.services.gemini_service import GeminiService
from app.services.profile_service import upsert_user_profile_fields
from app.services.translation_service import TranslationService, normalize_lang

router = APIRouter(prefix="/eligibility", tags=["Eligibility"])


@router.post("/check", response_model=EligibilityCheckResponse)
def check_eligibility(
    payload: EligibilityCheckRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Evaluate a citizen profile against verified deterministic scheme rules."""
    flat_profile = payload.profile.to_flat_dict()
    engine = EligibilityEngine()
    gemini = GeminiService()
    translator = TranslationService()
    req_lang = normalize_lang(payload.language)

    query = db.query(Scheme).filter(Scheme.status == "active")
    if payload.scheme_ids:
        query = query.filter(Scheme.id.in_(payload.scheme_ids))
    if payload.state_filter and payload.state_filter.lower() not in ("all", "all india"):
        query = query.filter(
            or_(Scheme.state_name.ilike("All India"), Scheme.state_name.ilike(f"%{payload.state_filter}%"))
        )
    if payload.category_filter and payload.category_filter.lower() != "all":
        query = query.filter(Scheme.category.ilike(f"%{payload.category_filter}%"))
    schemes = query.order_by(Scheme.is_featured.desc(), Scheme.name.asc()).all()

    eligible: List[SchemeEligibilityResult] = []
    potentially_eligible: List[SchemeEligibilityResult] = []
    needs_verification: List[SchemeEligibilityResult] = []
    not_eligible: List[SchemeEligibilityResult] = []
    summary_records = []

    for scheme in schemes:
        if not scheme.eligibility_rule:
            continue
        rule = scheme.eligibility_rule
        engine_res = engine.evaluate_scheme(
            scheme_id=scheme.id,
            scheme_name=scheme.name,
            scheme_name_hi=scheme.name_hi,
            rule_definition=rule.rule_definition,
            profile=flat_profile,
            language=req_lang,
        )

        localized_name = scheme.name
        localized_benefits = scheme.benefits
        localized_explanation = engine_res.explanation
        if req_lang == "hi":
            localized_name = scheme.name_hi
            localized_benefits = scheme.benefits_hi
        elif req_lang != "en":
            loc_fields = translator.get_localized_scheme(db, scheme, req_lang)
            localized_name = loc_fields["name"]
            localized_benefits = loc_fields["benefits"]
            localized_explanation = translator.translate_text(engine_res.explanation, req_lang)

        result_dict = {
            "scheme_id": scheme.id,
            "scheme_name": localized_name if req_lang not in ("en", "hi") else scheme.name,
            "scheme_name_hi": scheme.name_hi,
            "category": scheme.category,
            "benefits": localized_benefits,
            "status": engine_res.status,
            "conditions_passed": engine_res.conditions_passed,
            "conditions_failed": engine_res.conditions_failed,
            "missing_information": engine_res.missing_information,
            "missing_count": engine_res.missing_count,
            "exclusions_triggered": engine_res.exclusions_triggered,
            "explanation": localized_explanation,
            "recommended_action": engine_res.recommended_action,
            "verification_reason": engine_res.verification_reason,
            "verification_portal": engine_res.verification_portal,
            "official_url": scheme.official_url,
            "rule_source": rule.rule_source,
            "verification_status": rule.verification_status,
            "last_verified_at": rule.last_verified_at,
            "disclaimer": engine_res.disclaimer,
        }

        ai_expl = None
        if payload.include_ai_explanation and engine_res.status in ("ELIGIBLE", "POTENTIALLY_ELIGIBLE", "NEEDS_VERIFICATION"):
            ai_expl = gemini.explain_eligibility(result_dict, language=req_lang)

        item = SchemeEligibilityResult(
            **result_dict,
            ai_explanation=ai_expl,
            required_documents=[RequiredDocumentOut.model_validate(d) for d in scheme.required_documents],
        )

        summary_records.append(
            {
                "scheme_id": scheme.id,
                "scheme_name": scheme.name,
                "status": engine_res.status,
            }
        )

        if engine_res.status == "ELIGIBLE":
            eligible.append(item)
        elif engine_res.status == "NEEDS_VERIFICATION":
            needs_verification.append(item)
        elif engine_res.status == "POTENTIALLY_ELIGIBLE":
            potentially_eligible.append(item)
        else:
            not_eligible.append(item)

    # Persist snapshot and profile update if user is authenticated
    if current_user:
        if payload.save_to_profile:
            upsert_user_profile_fields(
                db,
                current_user,
                payload.profile.model_dump(),
                overwrite_none=False,
            )

        db.add(
            EligibilityCheckHistory(
                user_id=current_user.id,
                profile_snapshot=flat_profile,
                results_summary=summary_records,
            )
        )
        db.commit()

    return EligibilityCheckResponse(
        checked_at=datetime.now(timezone.utc),
        language=payload.language,
        total_evaluated=len(eligible) + len(potentially_eligible) + len(needs_verification) + len(not_eligible),
        eligible=eligible,
        potentially_eligible=potentially_eligible,
        needs_verification=needs_verification,
        not_eligible=not_eligible,
    )


@router.get("/history", response_model=List[EligibilityHistoryOut])
def get_eligibility_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve saved eligibility check runs for the authenticated citizen."""
    rows = (
        db.query(EligibilityCheckHistory)
        .filter(EligibilityCheckHistory.user_id == current_user.id)
        .order_by(EligibilityCheckHistory.created_at.desc())
        .limit(20)
        .all()
    )
    return [EligibilityHistoryOut.model_validate(r) for r in rows]
