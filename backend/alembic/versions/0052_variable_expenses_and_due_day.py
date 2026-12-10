"""variable_expenses (despesa avulsa) e fixed_expenses.due_day (vencimento)

Revision ID: 0052
Revises: 0051
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0052"
down_revision: str | None = "0051"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "variable_expenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "professional_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("professionals.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("spent_on", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("label", sa.String(160), nullable=False),
        sa.Column("category", sa.String(80), nullable=True),
        sa.CheckConstraint("amount > 0", name="ck_variable_expenses_amount"),
    )
    op.create_index("ix_variable_expenses_professional_id", "variable_expenses", ["professional_id"])
    op.create_index(
        "ix_variable_expenses_professional_spent",
        "variable_expenses",
        ["professional_id", "spent_on"],
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'estetica_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON variable_expenses TO estetica_app;
            END IF;
        END
        $$;
        """
    )
    op.execute("ALTER TABLE variable_expenses ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE variable_expenses FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY tenant_isolation ON variable_expenses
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

    # Dia do mês em que a despesa fixa vence. NULL = não informado (nada é inventado).
    op.add_column("fixed_expenses", sa.Column("due_day", sa.SmallInteger(), nullable=True))
    op.create_check_constraint(
        "ck_fixed_expenses_due_day", "fixed_expenses", "due_day IS NULL OR (due_day BETWEEN 1 AND 31)"
    )


def downgrade() -> None:
    op.drop_constraint("ck_fixed_expenses_due_day", "fixed_expenses", type_="check")
    op.drop_column("fixed_expenses", "due_day")
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON variable_expenses")
    op.drop_table("variable_expenses")
