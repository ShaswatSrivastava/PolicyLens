"""Initial PolicyLens schema for PostgreSQL and SQLAlchemy.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-09
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("preferred_language", sa.String(length=10), nullable=False, server_default="en"),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="citizen"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "user_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("annual_income", sa.Float(), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("district", sa.String(length=100), nullable=True),
        sa.Column("occupation", sa.String(length=100), nullable=True),
        sa.Column("employment_status", sa.String(length=100), nullable=True),
        sa.Column("education", sa.String(length=100), nullable=True),
        sa.Column("gender", sa.String(length=30), nullable=True),
        sa.Column("social_category", sa.String(length=40), nullable=True),
        sa.Column("disability_status", sa.Boolean(), nullable=True),
        sa.Column("marital_status", sa.String(length=40), nullable=True),
        sa.Column("land_ownership", sa.Boolean(), nullable=True),
        sa.Column("is_income_tax_payer", sa.Boolean(), nullable=True),
        sa.Column("owns_pucca_house", sa.Boolean(), nullable=True),
        sa.Column("extra_attributes", JSONType, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_profiles_user_id", "user_profiles", ["user_id"], unique=True)

    op.create_table(
        "schemes",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("name_hi", sa.String(length=255), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("short_description_hi", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("description_hi", sa.Text(), nullable=False),
        sa.Column("department", sa.String(length=255), nullable=False),
        sa.Column("government_level", sa.String(length=40), nullable=False),
        sa.Column("state_name", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("benefit_type", sa.String(length=100), nullable=False),
        sa.Column("target_beneficiaries", sa.String(length=255), nullable=False),
        sa.Column("benefits", sa.Text(), nullable=False),
        sa.Column("benefits_hi", sa.Text(), nullable=False),
        sa.Column("eligibility_summary", sa.Text(), nullable=False),
        sa.Column("eligibility_summary_hi", sa.Text(), nullable=False),
        sa.Column("exclusion_summary", JSONType, nullable=False),
        sa.Column("application_process", JSONType, nullable=False),
        sa.Column("important_dates", sa.String(length=255), nullable=False),
        sa.Column("official_url", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("is_featured", sa.Boolean(), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_schemes_name", "schemes", ["name"])
    op.create_index("ix_schemes_category", "schemes", ["category"])
    op.create_index("ix_schemes_government_level", "schemes", ["government_level"])

    op.create_table(
        "eligibility_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.String(length=64), sa.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rule_definition", JSONType, nullable=False),
        sa.Column("rule_source", sa.String(length=500), nullable=False),
        sa.Column("verification_status", sa.String(length=30), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_eligibility_rules_scheme_id", "eligibility_rules", ["scheme_id"], unique=True)

    op.create_table(
        "required_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.String(length=64), sa.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("document_name", sa.String(length=255), nullable=False),
        sa.Column("document_name_hi", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False),
        sa.Column("condition_note", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_required_documents_scheme_id", "required_documents", ["scheme_id"])

    op.create_table(
        "eligibility_checks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("profile_snapshot", JSONType, nullable=False),
        sa.Column("results_summary", JSONType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_eligibility_checks_user_id", "eligibility_checks", ["user_id"])

    op.create_table(
        "application_checklists",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scheme_id", sa.String(length=64), sa.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("items", JSONType, nullable=False),
        sa.Column("progress", sa.Float(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_application_checklists_user_id", "application_checklists", ["user_id"])
    op.create_index("ix_application_checklists_scheme_id", "application_checklists", ["scheme_id"])

    op.create_table(
        "chat_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("conversation_id", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("metadata_json", JSONType, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_chat_history_user_id", "chat_history", ["user_id"])
    op.create_index("ix_chat_history_conversation_id", "chat_history", ["conversation_id"])

    op.create_table(
        "scheme_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.String(length=64), sa.ForeignKey("schemes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("document_name", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scheme_documents_content_hash", "scheme_documents", ["content_hash"], unique=True)

    op.create_table(
        "recently_viewed_schemes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scheme_id", sa.String(length=64), sa.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("viewed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_recently_viewed_schemes_user_id", "recently_viewed_schemes", ["user_id"])


def downgrade() -> None:
    op.drop_table("recently_viewed_schemes")
    op.drop_table("scheme_documents")
    op.drop_table("chat_history")
    op.drop_table("application_checklists")
    op.drop_table("eligibility_checks")
    op.drop_table("required_documents")
    op.drop_table("eligibility_rules")
    op.drop_table("schemes")
    op.drop_table("user_profiles")
    op.drop_table("users")
