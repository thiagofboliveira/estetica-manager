"""confirmed_via: quem confirmou a presença (PROFESSIONAL ou PATIENT) — PV-01

Mede o próprio recurso: sem isto não dá para saber se o link de confirmação
que a paciente recebe é usado, nem separar no-show evitado por ação dela.
Coluna nova e opcional nas duas tabelas que já têm confirmed_at; as linhas
antigas ficam NULL ("origem desconhecida"), nunca reescritas.

Revision ID: 0041
Revises: 0040
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0041"
down_revision: str | None = "0040"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    for table in ("sessions", "bookings"):
        op.add_column(table, sa.Column("confirmed_via", sa.String(16), nullable=True))
        op.create_check_constraint(
            f"ck_{table}_confirmed_via",
            table,
            "confirmed_via IS NULL OR confirmed_via IN ('PROFESSIONAL', 'PATIENT')",
        )


def downgrade() -> None:
    for table in ("sessions", "bookings"):
        op.drop_constraint(f"ck_{table}_confirmed_via", table, type_="check")
        op.drop_column(table, "confirmed_via")
