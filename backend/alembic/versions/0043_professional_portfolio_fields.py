"""Perfil público como portfólio: experiência, formação, região e avaliações

A página de agendamento vira também o "currículo" da profissional: o mesmo link
que ela cola na bio responde "quem é ela" antes de a paciente marcar. A cliente
zero relatou leads do Instagram que "pedem informações e não avançam".

Colunas opcionais; NULL = não exibir a seção. `practicing_since` guarda o ANO em
que começou, não "anos de experiência", para o número não envelhecer parado.

Revision ID: 0043
Revises: 0042
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0043"
down_revision: str | None = "0042"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("professionals", sa.Column("practicing_since", sa.SmallInteger(), nullable=True))
    op.add_column("professionals", sa.Column("credentials", sa.Text(), nullable=True))
    op.add_column("professionals", sa.Column("service_area", sa.String(160), nullable=True))
    op.add_column("professionals", sa.Column("reviews_url", sa.String(500), nullable=True))


def downgrade() -> None:
    op.drop_column("professionals", "reviews_url")
    op.drop_column("professionals", "service_area")
    op.drop_column("professionals", "credentials")
    op.drop_column("professionals", "practicing_since")
