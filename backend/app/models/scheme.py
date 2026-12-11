"""Government Scheme, RequiredDocument, SchemeDocument, and RecentlyViewedScheme models."""

from datetime import datetime, timezone
from typing import Any, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

JSONType = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Scheme(Base):
    """Verified Indian Government Scheme catalog entry."""

    __tablename__ = "schemes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    name_hi: Mapped[str] = mapped_column(String(255), nullable=False)
    short_description: Mapped[str] = mapped_column(Text, nullable=False)
    short_description_hi: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    description_hi: Mapped[str] = mapped_column(Text, nullable=False)
    department: Mapped[str] = mapped_column(String(255), nullable=False)
    government_level: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    state_name: Mapped[str] = mapped_column(String(100), default="All India", nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    benefit_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    target_beneficiaries: Mapped[str] = mapped_column(String(255), nullable=False)
    benefits: Mapped[str] = mapped_column(Text, nullable=False)
    benefits_hi: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility_summary: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility_summary_hi: Mapped[str] = mapped_column(Text, nullable=False)
    exclusion_summary: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    application_process: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    important_dates: Mapped[str] = mapped_column(String(255), nullable=False)
    official_url: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    eligibility_rule: Mapped[Optional["EligibilityRule"]] = relationship(
        "EligibilityRule", back_populates="scheme", uselist=False, cascade="all, delete-orphan"
    )
    required_documents: Mapped[List["RequiredDocument"]] = relationship(
        "RequiredDocument", back_populates="scheme", cascade="all, delete-orphan"
    )
    checklists: Mapped[List["ApplicationChecklist"]] = relationship(
        "ApplicationChecklist", back_populates="scheme", cascade="all, delete-orphan"
    )
    ingested_documents: Mapped[List["SchemeDocument"]] = relationship(
        "SchemeDocument", back_populates="scheme", cascade="all, delete-orphan"
    )


class RequiredDocument(Base):
    """Verified required document per scheme."""

    __tablename__ = "required_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scheme_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("schemes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    document_name: Mapped[str] = mapped_column(String(255), nullable=False)
    document_name_hi: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    condition_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    scheme: Mapped["Scheme"] = relationship("Scheme", back_populates="required_documents")


class SchemeDocument(Base):
    """Tracks ingested PDF or official knowledge-base documents stored in ChromaDB."""

    __tablename__ = "scheme_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scheme_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("schemes.id", ondelete="SET NULL"), index=True, nullable=True
    )
    document_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    scheme: Mapped[Optional["Scheme"]] = relationship("Scheme", back_populates="ingested_documents")


class RecentlyViewedScheme(Base):
    """Tracks recently viewed schemes per user for the personalized dashboard."""

    __tablename__ = "recently_viewed_schemes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    scheme_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("schemes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    viewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="recent_views")
    scheme: Mapped["Scheme"] = relationship("Scheme")


class SchemeTranslation(Base):
    """Cached multilingual translations for schemes across Indian languages."""

    __tablename__ = "scheme_translations"
    __table_args__ = (
        UniqueConstraint("scheme_id", "language_code", name="uq_scheme_lang"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scheme_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("schemes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    language_code: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    short_description: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    benefits: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility_summary: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    scheme: Mapped["Scheme"] = relationship("Scheme")
