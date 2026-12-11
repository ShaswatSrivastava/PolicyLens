"""User and UserProfile SQLAlchemy models."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

JSONType = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Registered citizen or administrator account."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="citizen", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    profile: Mapped[Optional["UserProfile"]] = relationship(
        "UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    checklists: Mapped[List["ApplicationChecklist"]] = relationship(
        "ApplicationChecklist", back_populates="user", cascade="all, delete-orphan"
    )
    chat_messages: Mapped[List["ChatHistory"]] = relationship(
        "ChatHistory", back_populates="user", cascade="all, delete-orphan"
    )
    eligibility_checks: Mapped[List["EligibilityCheckHistory"]] = relationship(
        "EligibilityCheckHistory", back_populates="user", cascade="all, delete-orphan"
    )
    recent_views: Mapped[List["RecentlyViewedScheme"]] = relationship(
        "RecentlyViewedScheme", back_populates="user", cascade="all, delete-orphan"
    )


class UserProfile(Base):
    """Structured demographic and socio-economic profile for eligibility matching."""

    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    annual_income: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    district: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    occupation: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    employment_status: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    education: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    social_category: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    disability_status: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    marital_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    land_ownership: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_income_tax_payer: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    owns_pucca_house: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    extra_attributes: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="profile")
