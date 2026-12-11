"""Authentication, user profile, and personalized dashboard endpoints."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.database.connection import get_db
from app.models.chat import ChatHistory
from app.models.checklist import ApplicationChecklist
from app.models.scheme import RecentlyViewedScheme, Scheme
from app.models.user import User, UserProfile
from app.schemas.auth import (
    AuthTokenResponse,
    UserLoginRequest,
    UserProfileSchema,
    UserRegisterRequest,
    UserResponse,
    UserUpdateRequest,
)
from app.services.checklist_service import to_checklist_out
from app.services.eligibility_engine import EligibilityEngine, compute_profile_completion
from app.services.profile_service import profile_to_dict, upsert_user_profile_fields

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_user(user: User) -> UserResponse:
    profile_schema = UserProfileSchema.model_validate(user.profile) if user.profile else None
    completion = compute_profile_completion(profile_to_dict(user.profile))
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        preferred_language=user.preferred_language,
        role=user.role,
        created_at=user.created_at,
        profile=profile_schema,
        profile_completion=completion,
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    """Register a new citizen account with hashed password and empty profile."""
    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower().strip(),
        hashed_password=hash_password(payload.password),
        preferred_language=payload.preferred_language,
        role="citizen",
    )
    db.add(user)
    db.flush()
    db.add(UserProfile(user_id=user.id, extra_attributes={}))
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, extra_claims={"role": user.role})
    return AuthTokenResponse(access_token=token, user=_serialize_user(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)):
    """Authenticate an existing user and return a JWT bearer token."""
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(subject=user.id, extra_claims={"role": user.role})
    return AuthTokenResponse(access_token=token, user=_serialize_user(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return current authenticated user and profile completion percentage."""
    return _serialize_user(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update user preferences and structured profile fields."""
    if payload.name is not None:
        current_user.name = payload.name.strip()
    if payload.preferred_language is not None:
        current_user.preferred_language = payload.preferred_language

    if payload.profile is not None:
        update_data = payload.profile.model_dump(exclude_unset=True)
        upsert_user_profile_fields(db, current_user, update_data, overwrite_none=True)

    db.commit()
    db.refresh(current_user)
    return _serialize_user(current_user)


@router.get("/dashboard")
def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Aggregate personalized dashboard cards: eligibility summary, checklists, views, chats."""
    profile_dict = profile_to_dict(current_user.profile)
    lang = current_user.preferred_language or "en"
    engine = EligibilityEngine()

    active_schemes = db.query(Scheme).filter(Scheme.status == "active").all()
    eligible_schemes: List[Dict[str, Any]] = []
    recommended_schemes: List[Dict[str, Any]] = []

    for s in active_schemes:
        if not s.eligibility_rule:
            continue
        res = engine.evaluate_scheme(
            scheme_id=s.id,
            scheme_name=s.name,
            scheme_name_hi=s.name_hi,
            rule_definition=s.eligibility_rule.rule_definition,
            profile=profile_dict,
            language=lang,
        )
        entry = {
            "id": s.id,
            "name": s.name,
            "name_hi": s.name_hi,
            "category": s.category,
            "benefits": s.benefits,
            "benefits_hi": s.benefits_hi,
            "official_url": s.official_url,
            "status": res.status,
            "explanation": res.explanation,
        }
        if res.status == "ELIGIBLE":
            eligible_schemes.append(entry)
        elif res.status == "POTENTIALLY_ELIGIBLE":
            recommended_schemes.append(entry)

    checklists_raw = (
        db.query(ApplicationChecklist)
        .filter(ApplicationChecklist.user_id == current_user.id)
        .order_by(ApplicationChecklist.updated_at.desc())
        .all()
    )
    checklists = [to_checklist_out(c).model_dump() for c in checklists_raw]

    recent_views_rows = (
        db.query(RecentlyViewedScheme)
        .filter(RecentlyViewedScheme.user_id == current_user.id)
        .order_by(RecentlyViewedScheme.viewed_at.desc())
        .limit(5)
        .all()
    )
    recently_viewed = [
        {
            "id": rv.scheme.id,
            "name": rv.scheme.name,
            "name_hi": rv.scheme.name_hi,
            "category": rv.scheme.category,
            "viewed_at": rv.viewed_at,
        }
        for rv in recent_views_rows
        if rv.scheme
    ]

    # Group recent AI assistant conversations
    conv_rows = (
        db.query(
            ChatHistory.conversation_id,
            func.max(ChatHistory.created_at).label("last_at"),
            func.count(ChatHistory.id).label("msg_count"),
        )
        .filter(ChatHistory.user_id == current_user.id)
        .group_by(ChatHistory.conversation_id)
        .order_by(func.max(ChatHistory.created_at).desc())
        .limit(5)
        .all()
    )
    recent_conversations = []
    for conv_id, last_at, msg_count in conv_rows:
        first_msg = (
            db.query(ChatHistory)
            .filter(
                ChatHistory.user_id == current_user.id,
                ChatHistory.conversation_id == conv_id,
                ChatHistory.role == "user",
            )
            .order_by(ChatHistory.created_at.asc())
            .first()
        )
        recent_conversations.append(
            {
                "conversation_id": conv_id,
                "title": (first_msg.message[:70] + "...") if first_msg and len(first_msg.message) > 70 else (first_msg.message if first_msg else "Conversation"),
                "last_message_at": last_at,
                "message_count": msg_count,
            }
        )

    return {
        "user": _serialize_user(current_user),
        "eligible_schemes": eligible_schemes,
        "recommended_schemes": recommended_schemes[:4],
        "checklists": checklists,
        "recently_viewed": recently_viewed,
        "recent_conversations": recent_conversations,
    }
