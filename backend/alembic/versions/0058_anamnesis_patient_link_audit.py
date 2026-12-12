"""anamnesis_submissions: como e quando a ficha foi ligada à cliente

Ficha que chega solta (link geral) passa a ser ligada sozinha pelo telefone + nome, ou à mão
pela profissional. Gravar a origem permite auditar e desfazer uma ligação automática errada.
Nulo = ligada na criação (link gerado já para a cliente ou a reserva) ou ainda solta.

Revision ID: 0058
Revises: 0057
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0058"
down_revision: str | None = "0057"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "anamnesis_submissions",
        sa.Column("patient_linked_via", sa.String(20), nullable=True),
    )
    op.add_column(
        "anamnesis_submissions",
        sa.Column("patient_linked_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_anamnesis_submissions_patient_linked_via",
        "anamnesis_submissions",
        "patient_linked_via IS NULL OR patient_linked_via IN ('AUTO_PHONE', 'MANUAL')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_anamnesis_submissions_patient_linked_via", "anamnesis_submissions", type_="check"
    )
    op.drop_column("anamnesis_submissions", "patient_linked_at")
    op.drop_column("anamnesis_submissions", "patient_linked_via")
