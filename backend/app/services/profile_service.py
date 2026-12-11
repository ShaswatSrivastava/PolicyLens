"""Shared helper functions for UserProfile serialization and updates."""

from typing import Any, Dict, Iterable, Optional

from sqlalchemy.orm import Session

from app.models.user import User, UserProfile

STANDARD_PROFILE_FIELDS = (
    "age",
    "annual_income",
    "state",
    "district",
    "occupation",
    "employment_status",
    "education",
    "gender",
    "social_category",
    "disability_status",
    "marital_status",
    "land_ownership",
    "is_income_tax_payer",
    "owns_pucca_house",
)

EXTRA_PROFILE_KEYS = (
    "has_girl_child_under_10",
    "girl_child_age",
    "is_street_vendor",
    "has_vending_certificate",
    "is_enrolled_fulltime_degree",
    "class12_above_80_percentile",
    "is_bpl_or_secc",
    "urban_or_rural",
    "is_govt_employee",
    "monthly_pension",
    "has_bank_account",
    "availing_other_scholarship",
)


def profile_to_dict(profile: Optional[UserProfile]) -> Dict[str, Any]:
    """Flatten UserProfile standard columns and extra_attributes into a dict."""
    if not profile:
        return {}
    data: Dict[str, Any] = {
        field: getattr(profile, field) for field in STANDARD_PROFILE_FIELDS
    }
    if profile.extra_attributes:
        data.update(profile.extra_attributes)
    return data


def upsert_user_profile_fields(
    db: Session,
    user: User,
    values: Dict[str, Any],
    extra_keys: Iterable[str] = EXTRA_PROFILE_KEYS,
    overwrite_none: bool = False,
) -> UserProfile:
    """Create or update a user's UserProfile from a structured attribute dict."""
    profile = user.profile
    if not profile:
        profile = UserProfile(user_id=user.id, extra_attributes={})
        db.add(profile)

    for field in STANDARD_PROFILE_FIELDS:
        if field in values:
            val = values[field]
            if val is not None or overwrite_none:
                setattr(profile, field, val)

    merged_extra = dict(profile.extra_attributes or {})
    for key in extra_keys:
        if key in values:
            val = values[key]
            if val is not None or overwrite_none:
                merged_extra[key] = val
    if isinstance(values.get("extra_attributes"), dict):
        merged_extra.update(values["extra_attributes"])
    profile.extra_attributes = merged_extra
    return profile
