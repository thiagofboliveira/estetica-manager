"""impersonation_audit/impersonation_actions: RLS ligada e fora da API pública

Revision ID: 0062
Revises: 0061
Create Date: 2026-12-17

As duas tabelas de log do "Entrar como" foram criadas sem RLS. No Supabase o
schema public é exposto pela API REST, e os papéis `anon`/`authenticated` (a
chave pública que vai no navegador) tinham SELECT/INSERT/UPDATE/DELETE/TRUNCATE
nelas: qualquer pessoa podia ler, forjar ou apagar a auditoria.

Esta migração não lê, altera nem apaga linha nenhuma: só muda permissões.
- Tira todo acesso de `anon` e `authenticated` (quando os papéis existem).
- Liga e força a RLS.
- `estetica_app` só lê e insere, e só na sessão de plataforma
  (`app.bypass_tenant`), que é a que a aplicação já usa para essas tabelas.
  Sem política de UPDATE/DELETE: o log continua só de acréscimo.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0062"
down_revision: str | None = "0061"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("impersonation_audit", "impersonation_actions")
PLATFORM_ONLY = "current_setting('app.bypass_tenant', true) = 'true'"


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'anon') THEN
                    REVOKE ALL ON {table} FROM anon;
                END IF;
                IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'authenticated') THEN
                    REVOKE ALL ON {table} FROM authenticated;
                END IF;
            END
            $$;
            """
        )
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'estetica_app') THEN
                    CREATE POLICY {table}_platform_read ON {table}
                      FOR SELECT TO estetica_app
                      USING ({PLATFORM_ONLY});
                    CREATE POLICY {table}_platform_insert ON {table}
                      FOR INSERT TO estetica_app
                      WITH CHECK ({PLATFORM_ONLY});
                END IF;
            END
            $$;
            """
        )


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        op.execute(f"DROP POLICY IF EXISTS {table}_platform_insert ON {table}")
        op.execute(f"DROP POLICY IF EXISTS {table}_platform_read ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
        # Os GRANTs de anon/authenticated não voltam de propósito: eram o furo.
