"""Assistente da página pública, fase 1 (BACKLOG_ASSISTENTE_HIBRIDO.md)

- procedures: description, preparation, aftercare (AST-C1). Conteúdo que o
  chat mostra; sem ele nem botão nem IA têm o que responder.
- professionals.payment_methods (AST-C3): "aceita cartão?" é das perguntas
  mais comuns e não tinha fonte.
- assistant_faqs (AST-C2): dúvidas frequentes da profissional, opcionalmente
  ligadas a um procedimento. Tenant por professional_id (RLS) e clinic_id ao
  lado, para o futuro link por clínica (DEC-06).
- assistant_questions (AST-G3): dúvidas digitadas no campo livre do chat.
  Texto já chega mascarado (telefone, CPF, e-mail) pelo serviço.

Revision ID: 0063
Revises: 0062
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0063"
down_revision: str | None = "0062"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Colunas e RLS escritos por extenso, sem helper: o teste de arquitetura
# (test_toda_tabela_com_professional_id_tem_rls_nas_migrations) lê o texto
# desta migration e só confere o que estiver escrito literalmente.


def upgrade() -> None:
    op.add_column("procedures", sa.Column("description", sa.String(500), nullable=True))
    op.add_column("procedures", sa.Column("preparation", sa.String(1500), nullable=True))
    op.add_column("procedures", sa.Column("aftercare", sa.String(1500), nullable=True))
    op.add_column(
        "professionals", sa.Column("payment_methods", sa.String(300), nullable=True)
    )

    op.create_table(
        "assistant_faqs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "professional_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("professionals.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "clinic_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("clinics.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "procedure_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("procedures.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("question", sa.String(200), nullable=False),
        sa.Column("answer", sa.String(1000), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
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
    )
    op.create_index(
        "ix_assistant_faqs_professional_position",
        "assistant_faqs",
        ["professional_id", "position"],
    )

    op.create_table(
        "assistant_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "professional_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("professionals.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "clinic_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("clinics.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("text", sa.String(500), nullable=False),
        sa.Column("origin", sa.String(30), nullable=True),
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
    )
    op.create_index(
        "ix_assistant_questions_professional_created",
        "assistant_questions",
        ["professional_id", "created_at"],
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'estetica_app') THEN
                    GRANT SELECT, INSERT, UPDATE, DELETE ON assistant_faqs TO estetica_app;
                END IF;
            END
            $$;
            """
        )
        op.execute("ALTER TABLE assistant_faqs ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE assistant_faqs FORCE ROW LEVEL SECURITY")
        op.execute(
            """
            CREATE POLICY tenant_isolation ON assistant_faqs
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
                    GRANT SELECT, INSERT, UPDATE, DELETE ON assistant_questions TO estetica_app;
                END IF;
            END
            $$;
            """
        )
        op.execute("ALTER TABLE assistant_questions ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE assistant_questions FORCE ROW LEVEL SECURITY")
        op.execute(
            """
            CREATE POLICY tenant_isolation ON assistant_questions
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
    bind = op.get_bind()
    for t in ("assistant_questions", "assistant_faqs"):
        if bind.dialect.name == "postgresql":
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {t}")
        op.drop_table(t)
    op.drop_column("professionals", "payment_methods")
    op.drop_column("procedures", "aftercare")
    op.drop_column("procedures", "preparation")
    op.drop_column("procedures", "description")
