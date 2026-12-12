"""procedures.image_url vira TEXT: foto enviada pela plataforma (data URL), não só link

Revision ID: 0057
Revises: 0056
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0057"
down_revision: str | None = "0056"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "procedures",
        "image_url",
        type_=sa.Text(),
        existing_type=sa.String(500),
        existing_nullable=True,
    )


def downgrade() -> None:
    # Foto enviada (data URL) não cabe em 500 caracteres: volta para a foto automática.
    op.execute("UPDATE procedures SET image_url = NULL WHERE length(image_url) > 500")
    op.alter_column(
        "procedures",
        "image_url",
        type_=sa.String(500),
        existing_type=sa.Text(),
        existing_nullable=True,
    )
