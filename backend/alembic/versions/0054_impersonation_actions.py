"""impersonation_actions: o que o Super Admin alterou ao usar "Entrar como"

Revision ID: 0054
Revises: 0053
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0054"
down_revision: str | None = "0053"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "impersonation_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("path", sa.String(500), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_impersonation_actions_actor_id", "impersonation_actions", ["actor_id"])
    op.create_index("ix_impersonation_actions_target_id", "impersonation_actions", ["target_id"])
    op.create_index("ix_impersonation_actions_created_at", "impersonation_actions", ["created_at"])
    # Append-only: a aplicação só insere e lê.
    op.execute("GRANT SELECT, INSERT ON impersonation_actions TO estetica_app")


def downgrade() -> None:
    op.drop_table("impersonation_actions")
