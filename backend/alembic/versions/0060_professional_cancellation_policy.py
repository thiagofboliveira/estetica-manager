"""professionals.cancellation_policy: política de cancelamento na página pública

Texto livre da profissional (até 600 caracteres). NULL = a seção não aparece.

Revision ID: 0060
Revises: 0059
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0060"
down_revision: str | None = "0059"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "professionals",
        sa.Column("cancellation_policy", sa.String(600), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("professionals", "cancellation_policy")
