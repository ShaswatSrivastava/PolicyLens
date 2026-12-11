"""EligibilityRule and EligibilityCheckHistory SQLAlchemy models."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

JSONType = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EligibilityRule(Base):
    """Structured deterministic eligibility rule definition for a scheme."""

    __tablename__ = "eligibility_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scheme_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("schemes.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    rule_definition: Mapped[Dict[str, Any]] = mapped_column(JSONType, nullable=False)
    rule_source: Mapped[str] = mapped_column(String(500), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(30), default="VERIFIED", nullable=False)
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    scheme: Mapped["Scheme"] = relationship("Scheme", back_populates="eligibility_rule")


class EligibilityCheckHistory(Base):
    """Saved eligibility check run for auditability and user history."""

    __tablename__ = "eligibility_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True
    )
    profile_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSONType, nullable=False)
    results_summary: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped[Optional["User"]] = relationship("User", back_populates="eligibility_checks")
