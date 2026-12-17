"""plans e plan_features: funcionalidades ligadas por plano no Super Admin

Antes, o único "plano" era `subscriptions.plan_id = 'pro'` (preço no código) e
`clinics.plan`, um texto livre. Agora cada plano tem a sua lista de
funcionalidades ligadas, editável pela tela de Planos do Super Admin.

Semente:
- `pro` (Lumina Pro): tudo ligado. É o plano de todas as assinaturas que já
  existem, então nenhuma clínica perde nada com esta migration.
- `essencial` (Lumina Essencial): plano de entrada, com estoque e Clube VIP
  desligados. Vira o padrão das clínicas novas (sugestão do revisor: mostrar à
  esteticista nova só o que serve a lucro real e trazer clientes de volta).

Revision ID: 0061
Revises: 0060
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0061"
down_revision: str | None = "0060"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "plans",
        sa.Column("id", sa.String(50), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    # No máximo um plano padrão.
    op.create_index(
        "uq_plans_single_default",
        "plans",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )
    op.create_table(
        "plan_features",
        sa.Column(
            "plan_id",
            sa.String(50),
            sa.ForeignKey("plans.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("feature_key", sa.String(50), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.execute(
        """
        INSERT INTO plans (id, name, description, is_default, sort_order) VALUES
          ('essencial', 'Lumina Essencial',
           'Plano de entrada: lucro real, agenda, pacientes e retorno de clientes.', true, 10),
          ('pro', 'Lumina Pro', 'Todas as funcionalidades.', false, 20)
        ON CONFLICT (id) DO NOTHING;
        INSERT INTO plan_features (plan_id, feature_key, enabled) VALUES
          ('essencial', 'stock', false),
          ('essencial', 'vip_club', false),
          ('pro', 'stock', true),
          ('pro', 'vip_club', true)
        ON CONFLICT DO NOTHING;
        """
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'estetica_app') THEN
                    GRANT SELECT, INSERT, UPDATE, DELETE ON plans TO estetica_app;
                    GRANT SELECT, INSERT, UPDATE, DELETE ON plan_features TO estetica_app;
                END IF;
            END
            $$;
            """
        )
        # Configuração da plataforma: toda clínica lê (precisa saber o que o
        # plano dela libera); só a sessão do Super Admin (bypass) escreve.
        for table in ("plans", "plan_features"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"""
                CREATE POLICY {table}_read ON {table}
                  FOR SELECT TO estetica_app
                  USING (true);
                """
            )
            op.execute(
                f"""
                CREATE POLICY {table}_platform_write ON {table}
                  FOR ALL TO estetica_app
                  USING (current_setting('app.bypass_tenant', true) = 'true')
                  WITH CHECK (current_setting('app.bypass_tenant', true) = 'true');
                """
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table in ("plan_features", "plans"):
            op.execute(f"DROP POLICY IF EXISTS {table}_platform_write ON {table}")
            op.execute(f"DROP POLICY IF EXISTS {table}_read ON {table}")
    op.drop_table("plan_features")
    op.drop_index("uq_plans_single_default", table_name="plans")
    op.drop_table("plans")
