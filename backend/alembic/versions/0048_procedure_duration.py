"""procedures.duration_minutes: duração do atendimento

Revision ID: 0048
Revises: 0047
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0048"
down_revision: str | None = "0047"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # NULL = "usa o horário padrão da agenda". Sem default inventado para os
    # procedimentos que já existem.
    op.add_column("procedures", sa.Column("duration_minutes", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_procedures_duration_range",
        "procedures",
        "duration_minutes IS NULL OR (duration_minutes BETWEEN 5 AND 480)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_procedures_duration_range", "procedures", type_="check")
    op.drop_column("procedures", "duration_minutes")
