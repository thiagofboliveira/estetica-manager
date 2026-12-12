"""professionals.instagram_handle e address: identidade na página pública (RP-02)

Revision ID: 0055
Revises: 0054
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0055"
# Encadeada na 0054 (auditoria do "Entrar como", RS-02).
down_revision: str | None = "0054"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "professionals", sa.Column("instagram_handle", sa.String(30), nullable=True)
    )
    op.add_column("professionals", sa.Column("address", sa.String(200), nullable=True))


def downgrade() -> None:
    op.drop_column("professionals", "address")
    op.drop_column("professionals", "instagram_handle")
