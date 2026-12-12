"""sale_payments: venda paga em mais de uma forma (RV-02)

Só vendas divididas têm linhas aqui; as de uma forma só seguem como estão (sem backfill).
A soma de `amount` por venda é igual a sales.gross_amount (garantido pelo serviço).

Revision ID: 0056
Revises: 0055
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0056"
down_revision: str | None = "0055"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def upgrade() -> None:
    op.create_table(
        "sale_payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "professional_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("professionals.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("sale_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        # Tipo nativo que a 0002 já criou: reutiliza, não recria.
        sa.Column(
            "payment_method",
            postgresql.ENUM(name="payment_method", create_type=False),
            nullable=False,
        ),
        sa.Column("installments", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("fee_rate", sa.Numeric(5, 2), nullable=False),
        sa.Column("fee_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("anticipated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expected_receipt_date", sa.Date(), nullable=True),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["sale_id", "professional_id"],
            ["sales.id", "sales.professional_id"],
            name="fk_sale_payments_sale",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("sale_id", "payment_method", name="uq_sale_payments_method"),
        sa.CheckConstraint("amount > 0", name="ck_sale_payments_amount"),
        sa.CheckConstraint("installments BETWEEN 1 AND 24", name="ck_sale_payments_installments"),
    )
    op.create_index("ix_sale_payments_professional_id", "sale_payments", ["professional_id"])
    op.create_index("ix_sale_payments_sale_id", "sale_payments", ["sale_id"])
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'estetica_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON sale_payments TO estetica_app;
            END IF;
        END
        $$;
        """
    )
    op.execute("ALTER TABLE sale_payments ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE sale_payments FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY tenant_isolation ON sale_payments
            FOR ALL
            USING (
                current_setting('app.bypass_tenant', true) = 'true'
                OR professional_id = NULLIF(current_setting('app.professional_id', true), '')::uuid
            )
            WITH CHECK (
                current_setting('app.bypass_tenant', true) = 'true'
                OR professional_id = NULLIF(current_setting('app.professional_id', true), '')::uuid
            );
        """
    )


def downgrade() -> None:
    op.drop_table("sale_payments")
