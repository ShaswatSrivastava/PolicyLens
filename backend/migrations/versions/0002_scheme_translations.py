"""Add scheme_translations cache table for all-India multilingual support.

Revision ID: 0002_scheme_translations
Revises: 0001_initial_schema
Create Date: 2026-12-10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_scheme_translations"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scheme_translations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.String(length=64), sa.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("language_code", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("benefits", sa.Text(), nullable=False),
        sa.Column("eligibility_summary", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("scheme_id", "language_code", name="uq_scheme_lang"),
    )
    op.create_index("ix_scheme_translations_scheme_id", "scheme_translations", ["scheme_id"])
    op.create_index("ix_scheme_translations_language_code", "scheme_translations", ["language_code"])


def downgrade() -> None:
    op.drop_table("scheme_translations")
