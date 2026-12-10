"""professionals.pix_key: chave Pix para gerar o "copia e cola" da cobrança

Revision ID: 0050
Revises: 0049
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0050"
down_revision: str | None = "0049"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("professionals", sa.Column("pix_key", sa.String(77), nullable=True))


def downgrade() -> None:
    op.drop_column("professionals", "pix_key")
