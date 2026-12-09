"""impersonation_audit: registro de quem o Super Admin viu como

Revision ID: 0045
Revises: 0044
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0045"
down_revision: str | None = "0044"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "impersonation_audit",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_impersonation_audit_actor_id", "impersonation_audit", ["actor_id"])
    op.create_index("ix_impersonation_audit_target_id", "impersonation_audit", ["target_id"])
    # Append-only: a aplicação só insere e lê.
    op.execute("GRANT SELECT, INSERT ON impersonation_audit TO estetica_app")


def downgrade() -> None:
    op.drop_table("impersonation_audit")
