"""work_days e schedule_blocks: horário de funcionamento, almoço, folgas e bloqueios

Revision ID: 0049
Revises: 0048
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0049"
down_revision: str | None = "0048"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_POLICY = """
    CREATE POLICY tenant_isolation ON {t}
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


def _tenant_columns() -> list[sa.Column]:
    return [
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
    ]


def _secure(table: str) -> None:
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'estetica_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO estetica_app;
            END IF;
        END
        $$;
        """
    )
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(_POLICY.format(t=table))


def upgrade() -> None:
    op.create_table(
        "work_days",
        *_tenant_columns(),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("is_open", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("break_start", sa.Time(), nullable=True),
        sa.Column("break_end", sa.Time(), nullable=True),
        sa.UniqueConstraint("professional_id", "weekday", name="uq_work_days_weekday"),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_work_days_weekday"),
        sa.CheckConstraint("end_time > start_time", name="ck_work_days_hours"),
        sa.CheckConstraint(
            "(break_start IS NULL AND break_end IS NULL) OR "
            "(break_start IS NOT NULL AND break_end IS NOT NULL AND break_end > break_start)",
            name="ck_work_days_break",
        ),
    )
    op.create_index("ix_work_days_professional_id", "work_days", ["professional_id"])
    _secure("work_days")

    op.create_table(
        "schedule_blocks",
        *_tenant_columns(),
        sa.Column("starts_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("ends_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("reason", sa.String(120), nullable=True),
        sa.CheckConstraint("ends_at > starts_at", name="ck_schedule_blocks_range"),
    )
    op.create_index(
        "ix_schedule_blocks_professional_starts",
        "schedule_blocks",
        ["professional_id", "starts_at"],
    )
    _secure("schedule_blocks")


def downgrade() -> None:
    for table in ("schedule_blocks", "work_days"):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.drop_table(table)
