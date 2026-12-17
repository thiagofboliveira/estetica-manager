"""Logs do "Entrar como" fechados para a chave pública (migração 0062).

`impersonation_audit` e `impersonation_actions` ficavam sem RLS e com acesso
total para `anon`/`authenticated`. Agora só a sessão de plataforma da
aplicação lê e insere, e ninguém pela aplicação altera ou apaga o log.
"""

from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.core.config import settings
from app.db.session import engine, tenant_session, unsafe_session_without_tenant

TABLES = ("impersonation_audit", "impersonation_actions")
SEEDED_PROFESSIONAL = "00000000-0000-0000-0000-000000000001"


def _owner_delete(table: str, row_id: str) -> None:
    """Limpa com o owner (como as migrations), porque a aplicação não apaga log."""
    owner = create_engine(settings.DATABASE_URL_MIGRATIONS or settings.DATABASE_URL)
    try:
        with owner.begin() as conn:
            conn.execute(text(f"DELETE FROM {table} WHERE id = :id"), {"id": row_id})
    finally:
        owner.dispose()


def _insert_sql(table: str) -> str:
    if table == "impersonation_audit":
        return (
            "INSERT INTO impersonation_audit (id, actor_id, target_id)"
            " VALUES (:id, :actor, :target)"
        )
    return (
        "INSERT INTO impersonation_actions (id, actor_id, target_id, method, path, status_code)"
        " VALUES (:id, :actor, :target, 'POST', '/teste-rls', 200)"
    )


@pytest.mark.parametrize("table", TABLES)
def test_rls_ligada_e_forcada(table: str):
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT c.relrowsecurity, c.relforcerowsecurity FROM pg_class c"
                " JOIN pg_namespace n ON n.oid = c.relnamespace"
                " WHERE n.nspname = 'public' AND c.relname = :t"
            ),
            {"t": table},
        ).one()
    assert row.relrowsecurity is True
    assert row.relforcerowsecurity is True


@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_papeis_da_chave_publica_sem_acesso(table: str, role: str):
    with engine.connect() as conn:
        if not conn.execute(
            text("SELECT EXISTS (SELECT FROM pg_roles WHERE rolname = :r)"), {"r": role}
        ).scalar():
            pytest.skip(f"papel {role} só existe no Supabase")
        for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE"):
            allowed = conn.execute(
                text("SELECT has_table_privilege(:r, :t, :p)"),
                {"r": role, "t": f"public.{table}", "p": privilege},
            ).scalar()
            assert allowed is False, f"{role} ainda tem {privilege} em {table}"


@pytest.mark.parametrize("table", TABLES)
def test_sessao_de_plataforma_insere_e_le_mas_nao_altera_nem_apaga(table: str):
    row_id, actor, target = str(uuid4()), str(uuid4()), str(uuid4())
    params = {"id": row_id, "actor": actor, "target": target}
    try:
        with unsafe_session_without_tenant("teste rls logs: inserir") as s:
            s.execute(text(_insert_sql(table)), params)

        with unsafe_session_without_tenant("teste rls logs: ler e tentar mudar") as s:
            assert s.execute(
                text(f"SELECT count(*) FROM {table} WHERE id = :id"), {"id": row_id}
            ).scalar() == 1
            updated = s.execute(
                text(f"UPDATE {table} SET actor_id = :t WHERE id = :id"),
                {"t": target, "id": row_id},
            )
            deleted = s.execute(text(f"DELETE FROM {table} WHERE id = :id"), {"id": row_id})
            assert updated.rowcount == 0
            assert deleted.rowcount == 0

        with unsafe_session_without_tenant("teste rls logs: conferir") as s:
            assert s.execute(
                text(f"SELECT actor_id::text FROM {table} WHERE id = :id"), {"id": row_id}
            ).scalar() == actor
    finally:
        _owner_delete(table, row_id)


@pytest.mark.parametrize("table", TABLES)
def test_sessao_de_clinica_nao_le_nem_insere(table: str):
    row_id = str(uuid4())
    try:
        with unsafe_session_without_tenant("teste rls logs: semear") as s:
            s.execute(
                text(_insert_sql(table)),
                {"id": row_id, "actor": str(uuid4()), "target": str(uuid4())},
            )

        with tenant_session(SEEDED_PROFESSIONAL) as s:
            assert s.execute(
                text(f"SELECT count(*) FROM {table} WHERE id = :id"), {"id": row_id}
            ).scalar() == 0

        with pytest.raises(DBAPIError), tenant_session(SEEDED_PROFESSIONAL) as s:
            s.execute(
                text(_insert_sql(table)),
                {"id": str(uuid4()), "actor": str(uuid4()), "target": str(uuid4())},
            )
    finally:
        _owner_delete(table, row_id)
