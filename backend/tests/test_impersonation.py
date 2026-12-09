"""'Ver como' do Super Admin vale no servidor (header X-Impersonate-User).

Antes, em produção, o botão só gravava um nome no sessionStorage e o token
continuava sendo o do Super Admin: a tela dizia "visão de X" e mostrava os
dados do próprio Super Admin.
"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import unsafe_session_without_tenant
from app.main import app

H = "X-Impersonate-User"
SUPER_ID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


OTHER_CLINIC = "00000000-0000-0000-0000-0000000000c2"


@pytest.fixture
def common_user():
    """Profissional comum (não Super Admin) em OUTRA clínica — o caso real do
    "Entrar como", e o que o RLS de tenant esconderia de uma sessão comum."""
    uid = str(uuid4())
    email = f"comum-{uid[:8]}@dev.local"
    with unsafe_session_without_tenant("teste impersonation: criar usuário") as s:
        s.execute(
            text(
                "INSERT INTO clinics (id, name, plan, is_active, created_at, updated_at)"
                " VALUES (:c, 'Outra clínica (teste)', 'standard', true, now(), now())"
                " ON CONFLICT (id) DO NOTHING"
            ),
            {"c": OTHER_CLINIC},
        )
        s.execute(
            text(
                "INSERT INTO users (id, name, email, is_active, role, is_superuser, clinic_id,"
                " terms_accepted_at, terms_version, created_at, updated_at)"
                " VALUES (:id, 'Profissional Comum', :email, true, 'professional', false,"
                " :c, now(), '2026-09-v1', now(), now())"
            ),
            {"id": uid, "email": email, "c": OTHER_CLINIC},
        )
        s.execute(
            text(
                "INSERT INTO professionals (id, user_id, name, timezone, is_active, clinic_id,"
                " slug, weekly_summary_enabled, weekly_summary_token, created_at, updated_at)"
                " VALUES (:id, :id, 'Profissional Comum', 'America/Sao_Paulo', true,"
                " :c, :slug, false, :tok, now(), now())"
            ),
            {"id": uid, "c": OTHER_CLINIC, "slug": f"comum-{uid[:8]}", "tok": uid.replace("-", "")},
        )
    yield uid, email
    with unsafe_session_without_tenant("teste impersonation: limpar") as s:
        s.execute(text("SELECT set_config('app.professional_id', :id, true)"), {"id": uid})
        s.execute(text("DELETE FROM events WHERE professional_id = :id"), {"id": uid})
        s.execute(text("DELETE FROM professionals WHERE id = :id"), {"id": uid})
        s.execute(text("DELETE FROM users WHERE id = :id"), {"id": uid})
        s.execute(text("DELETE FROM impersonation_audit WHERE target_id = :id"), {"id": uid})


def _login(client: TestClient, email: str | None = None) -> dict[str, str]:
    token = client.post("/dev/login", json={"email": email} if email else None).json()[
        "access_token"
    ]
    return {"Authorization": f"Bearer {token}"}


def test_super_admin_com_header_passa_a_ser_o_alvo(client, common_user):
    uid, _ = common_user
    h = _login(client)
    resp = client.get("/api/v1/users/me", headers={**h, H: uid})
    assert resp.status_code == 200, resp.text
    assert resp.json()["id"] == uid


def test_sem_header_continua_sendo_o_proprio_usuario(client, common_user):
    resp = client.get("/api/v1/users/me", headers=_login(client))
    assert resp.json()["id"] == SUPER_ID


def test_header_com_o_proprio_id_e_no_op(client):
    resp = client.get("/api/v1/users/me", headers={**_login(client), H: SUPER_ID})
    assert resp.status_code == 200
    assert resp.json()["id"] == SUPER_ID


def test_usuario_comum_com_header_recebe_403_e_nao_e_ignorado(client, common_user):
    uid, email = common_user
    h = _login(client, email)
    resp = client.get("/api/v1/users/me", headers={**h, H: SUPER_ID})
    assert resp.status_code == 403


def test_alvo_inexistente_404_e_header_invalido_400(client):
    h = _login(client)
    assert client.get("/api/v1/users/me", headers={**h, H: str(uuid4())}).status_code == 404
    assert client.get("/api/v1/users/me", headers={**h, H: "nao-e-uuid"}).status_code == 400


def test_inicio_da_visao_fica_auditado(client, common_user):
    uid, _ = common_user
    h = _login(client)
    resp = client.post("/api/v1/super-admin/impersonation", json={"target_user_id": uid}, headers=h)
    assert resp.status_code == 204, resp.text
    with unsafe_session_without_tenant("teste impersonation: ler auditoria") as s:
        n = s.execute(
            text("SELECT count(*) FROM impersonation_audit WHERE actor_id = :a AND target_id = :t"),
            {"a": SUPER_ID, "t": uid},
        ).scalar()
    assert n == 1


def test_auditoria_recusa_usuario_comum(client, common_user):
    uid, email = common_user
    resp = client.post(
        "/api/v1/super-admin/impersonation",
        json={"target_user_id": SUPER_ID},
        headers=_login(client, email),
    )
    assert resp.status_code == 403
