"""Export all SQLAlchemy models so Alembic autogenerate and metadata.create_all discover them."""

from app.models.chat import ChatHistory
from app.models.checklist import ApplicationChecklist
from app.models.eligibility import EligibilityCheckHistory, EligibilityRule
from app.models.scheme import (
    RecentlyViewedScheme,
    RequiredDocument,
    Scheme,
    SchemeDocument,
    SchemeTranslation,
)
from app.models.user import User, UserProfile

__all__ = [
    "User",
    "UserProfile",
    "Scheme",
    "RequiredDocument",
    "SchemeDocument",
    "SchemeTranslation",
    "RecentlyViewedScheme",
    "EligibilityRule",
    "EligibilityCheckHistory",
    "ApplicationChecklist",
    "ChatHistory",
]
