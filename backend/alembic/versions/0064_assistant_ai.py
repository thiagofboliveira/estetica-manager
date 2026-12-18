"""Assistente da página pública com IA (DEC-08)

- clinics.assistant_ai_enabled: liga/desliga por clínica, no painel super-admin.
  Desligado por padrão: a IA só responde onde alguém ligou de propósito.
- clinics.assistant_ai_monthly_cap: teto de respostas da IA por mês (custo com
  teto, OWASP LLM10). Ao estourar, o chat volta para os botões sem erro.
- assistant_questions ganha a resposta: status, texto, categoria, serviço citado,
  tokens e o motivo quando a validação descartou. A profissional revisa ali o
  que a IA respondeu. Tabela já tem RLS (0063); colunas novas.
- Política extra **só de leitura** em assistant_questions para a visão de
  plataforma (app.bypass_tenant, mesmo padrão da 0016): o teto mensal e o painel
  super-admin somam o uso da clínica inteira. Sem ela o FORCE RLS escondia as
  linhas, o uso dava sempre 0 e o teto nunca disparava. Escrita continua só
  pela tenant_isolation.

Revision ID: 0064
Revises: 0063
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0064"
down_revision: str | None = "0063"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "clinics",
        sa.Column(
            "assistant_ai_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
    )
    op.add_column(
        "clinics",
        sa.Column(
            "assistant_ai_monthly_cap", sa.Integer(), nullable=False, server_default="300"
        ),
    )
    op.add_column("assistant_questions", sa.Column("status", sa.String(20), nullable=True))
    op.add_column("assistant_questions", sa.Column("answer", sa.String(600), nullable=True))
    op.add_column(
        "assistant_questions", sa.Column("answer_category", sa.String(30), nullable=True)
    )
    op.add_column(
        "assistant_questions",
        sa.Column(
            "answer_procedure_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("procedures.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("assistant_questions", sa.Column("reject_reason", sa.String(40), nullable=True))
    op.add_column("assistant_questions", sa.Column("tokens_in", sa.Integer(), nullable=True))
    op.add_column("assistant_questions", sa.Column("tokens_out", sa.Integer(), nullable=True))
    # Teto mensal por clínica: conta as respostas da IA do mês.
    op.create_index(
        "ix_assistant_questions_clinic_created",
        "assistant_questions",
        ["clinic_id", "created_at"],
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            """
            CREATE POLICY platform_read ON assistant_questions
                FOR SELECT
                USING (current_setting('app.bypass_tenant', true) = 'true')
            """
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS platform_read ON assistant_questions")
    op.drop_index("ix_assistant_questions_clinic_created", table_name="assistant_questions")
    for col in (
        "tokens_out",
        "tokens_in",
        "reject_reason",
        "answer_procedure_id",
        "answer_category",
        "answer",
        "status",
    ):
        op.drop_column("assistant_questions", col)
    op.drop_column("clinics", "assistant_ai_monthly_cap")
    op.drop_column("clinics", "assistant_ai_enabled")
