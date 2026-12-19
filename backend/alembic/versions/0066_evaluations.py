"""Ficha de avaliação preenchida pela profissional na consulta (EV-01)

- evaluation_questions: perguntas editáveis da ficha (seção, tipo, opções).
  Tabela própria, e não um `kind` na anamnese: a anamnese é preenchida pela
  paciente num link público com TCLE e alerta de risco; a avaliação é
  preenchida pela profissional dentro do app, uma por data, e vira histórico.
- evaluations: uma avaliação por paciente e data. `answers` guarda uma cópia
  do enunciado de cada pergunta no momento do preenchimento, para que editar
  a ficha depois não reescreva avaliações antigas (mesma lógica do I3).

Dado de saúde (LGPD): as duas tabelas têm RLS ENABLE+FORCE com USING e
WITH CHECK, como o resto do tenant.

Revision ID: 0066
Revises: 0065
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0066"
down_revision: str | None = "0065"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "evaluation_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "professional_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("professionals.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("section", sa.String(120), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("field_type", sa.String(30), nullable=False),
        sa.Column("options", postgresql.JSONB(), nullable=True),
        sa.Column("is_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        *_timestamps(),
    )
    op.create_index(
        "ix_evaluation_questions_professional_order",
        "evaluation_questions",
        ["professional_id", "order_index"],
    )

    op.create_table(
        "evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "professional_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("professionals.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "patient_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("evaluated_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column(
            "answers",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        *_timestamps(),
    )
    op.create_index(
        "ix_evaluations_professional_patient_date",
        "evaluations",
        ["professional_id", "patient_id", "evaluated_at"],
    )

    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # RLS escrita por tabela, com o nome literal: é o que o teste de arquitetura
    # (test_toda_tabela_com_professional_id_tem_rls_nas_migrations) procura.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'estetica_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON evaluation_questions TO estetica_app;
            END IF;
        END
        $$;
        """
    )
    op.execute("ALTER TABLE evaluation_questions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE evaluation_questions FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY tenant_isolation ON evaluation_questions
            FOR ALL
            USING (
                professional_id = NULLIF(current_setting('app.professional_id', true), '')::uuid
            )
            WITH CHECK (
                professional_id = NULLIF(current_setting('app.professional_id', true), '')::uuid
            )
        """
    )

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'estetica_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON evaluations TO estetica_app;
            END IF;
        END
        $$;
        """
    )
    op.execute("ALTER TABLE evaluations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE evaluations FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY tenant_isolation ON evaluations
            FOR ALL
            USING (
                professional_id = NULLIF(current_setting('app.professional_id', true), '')::uuid
            )
            WITH CHECK (
                professional_id = NULLIF(current_setting('app.professional_id', true), '')::uuid
            )
        """
    )


def downgrade() -> None:
    op.drop_index("ix_evaluations_professional_patient_date", table_name="evaluations")
    op.drop_table("evaluations")
    op.drop_index(
        "ix_evaluation_questions_professional_order", table_name="evaluation_questions"
    )
    op.drop_table("evaluation_questions")
