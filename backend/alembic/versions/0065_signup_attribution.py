"""Origem do cadastro público (medição de aquisição)

- clinics.signup_attribution (JSONB, opcional): de onde veio a clínica que se
  cadastrou sozinha pela landing — utm_source/medium/campaign/content/term,
  o site de origem (referrer, só o domínio) e a página de entrada. Gravado uma
  vez no POST /public/signup e nunca editado. Clínicas antigas ficam NULL.
- Sem dado pessoal: nada aqui identifica a pessoa, só a campanha.
- clinics é tabela de plataforma (sem professional_id); coluna nova, sem RLS nova.

Revision ID: 0065
Revises: 0064
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0065"
down_revision: str | None = "0064"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "clinics",
        sa.Column(
            "signup_attribution",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("clinics", "signup_attribution")
