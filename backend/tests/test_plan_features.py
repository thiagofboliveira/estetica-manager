"""Funcionalidades ligadas por plano (tela de Planos do Super Admin)."""

from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api import deps
from app.core.config import settings
from app.db.session import unsafe_session_without_tenant
from app.domain.billing.plan_features import (
    FEATURE_KEYS,
    STOCK,
    VIP_CLUB,
    resolve_features,
)
from app.main import app
from app.models.clinic import Clinic
from app.models.patient import Patient
from app.models.plan import Plan, PlanFeature
from app.models.professional import Professional
from app.models.subscription import Subscription
from app.models.user import User
from tests.conftest import BASELINE_ID
from tests.plan_helpers import put_clinic_on_plan

# --- Domínio ------------------------------------------------------------------


def test_funcionalidade_sem_linha_conta_como_ligada():
    assert resolve_features({}) == {key: True for key in FEATURE_KEYS}


def test_funcionalidade_desligada_no_plano_fica_desligada():
    out = resolve_features({STOCK: False, "inexistente": False})
    assert out[STOCK] is False
    assert out[VIP_CLUB] is True
    assert "inexistente" not in out


# --- Integração ----------------------------------------------------------------


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield TestClient(app)
    app.dependency_overrides.clear()


def _clinic_with_admin(
    plan_id: str | None, referral_code: str | None = None
) -> tuple[UUID, UUID]:
    clinic_id, user_id = uuid4(), uuid4()
    with unsafe_session_without_tenant("setup plan features test") as session:
        session.add(Clinic(id=clinic_id, name=f"Clínica {clinic_id.hex[:6]}"))
        session.flush()
        if plan_id is not None:
            put_clinic_on_plan(session, clinic_id, plan_id)
        session.add(
            User(
                id=user_id,
                clinic_id=clinic_id,
                name="Dra. Teste",
                email=f"teste_{user_id.hex[:8]}@example.com",
                role="admin",
                is_active=True,
            )
        )
        session.flush()
        session.add(
            Professional(
                id=user_id,
                user_id=user_id,
                clinic_id=clinic_id,
                name="Dra. Teste",
                slug=f"dra-teste-{user_id.hex[:8]}",
                timezone="America/Sao_Paulo",
                is_active=True,
            )
        )
        session.flush()
        if referral_code:
            session.add(
                Patient(
                    professional_id=user_id,
                    name="Paciente Teste",
                    phone="+5511900000000",
                    referral_code=referral_code,
                    loyalty_points=10,
                    vip_tier="SILVER",
                    is_active=True,
                    created_at=datetime.now(UTC),
                    updated_at=datetime.now(UTC),
                )
            )
            session.flush()
    return clinic_id, user_id


def _login(user_id: UUID) -> None:
    app.dependency_overrides[deps.get_current_professional_id] = lambda: user_id


def test_clinica_no_essencial_nao_ve_estoque_nem_clube_vip(client: TestClient):
    code = f"VIP-{uuid4().hex[:6].upper()}"
    _, user_id = _clinic_with_admin("essencial", referral_code=code)
    _login(user_id)

    me = client.get("/api/v1/plan-features/me")
    assert me.status_code == 200, me.text
    assert me.json()["plan_id"] == "essencial"
    assert me.json()["features"] == {STOCK: False, VIP_CLUB: False}

    for path in ("/api/v1/supplies", "/api/v1/vials", "/api/v1/loyalty/rewards"):
        resp = client.get(path)
        assert resp.status_code == 403, (path, resp.text)

    app.dependency_overrides.clear()
    assert client.get(f"/api/v1/loyalty/public-card/{code}").status_code == 404


def test_clinica_no_pro_ve_tudo(client: TestClient):
    code = f"VIP-{uuid4().hex[:6].upper()}"
    _, user_id = _clinic_with_admin("pro", referral_code=code)
    _login(user_id)

    me = client.get("/api/v1/plan-features/me").json()
    assert me["plan_id"] == "pro"
    assert me["features"] == {STOCK: True, VIP_CLUB: True}
    for path in ("/api/v1/supplies", "/api/v1/vials", "/api/v1/loyalty/rewards"):
        assert client.get(path).status_code == 200, path

    app.dependency_overrides.clear()
    assert client.get(f"/api/v1/loyalty/public-card/{code}").status_code == 200


def test_clinica_nova_sem_assinatura_nasce_no_plano_padrao(client: TestClient):
    clinic_id, user_id = _clinic_with_admin(None)
    _login(user_id)

    assert client.get("/api/v1/billing/status").json()["plan_id"] == "essencial"
    with unsafe_session_without_tenant("check default plan") as session:
        sub = session.scalars(
            select(Subscription).where(Subscription.clinic_id == clinic_id)
        ).one()
        assert sub.plan_id == "essencial"


def test_super_admin_e_superusuario_passam_pelo_plano(client: TestClient):
    _login(BASELINE_ID)
    me = client.get("/api/v1/plan-features/me").json()
    assert me["plan_id"] is None
    assert all(me["features"].values())
    assert client.get("/api/v1/supplies").status_code == 200


def test_tela_de_planos_so_para_super_admin(client: TestClient):
    _, user_id = _clinic_with_admin("pro")
    _login(user_id)
    assert client.get("/api/v1/super-admin/plans").status_code == 403
    assert (
        client.put(
            f"/api/v1/super-admin/plans/pro/features/{STOCK}", json={"enabled": False}
        ).status_code
        == 403
    )


@pytest.fixture
def restore_plans() -> Iterator[None]:
    """Os testes abaixo mexem nos planos de todo mundo: volta a semente no fim."""
    yield
    with unsafe_session_without_tenant("restore plan seed") as session:
        for row in session.scalars(select(PlanFeature)):
            row.enabled = row.plan_id == "pro"
        for plan in session.scalars(select(Plan)):
            plan.is_default = False
        session.flush()
        session.get(Plan, "essencial").is_default = True


def test_super_admin_liga_funcionalidade_e_muda_plano_da_clinica(
    client: TestClient, restore_plans: None
):
    clinic_id, user_id = _clinic_with_admin("essencial")

    _login(BASELINE_ID)
    overview = client.get("/api/v1/super-admin/plans")
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert [f["key"] for f in body["features"]] == [STOCK, VIP_CLUB]
    plans = {p["id"]: p for p in body["plans"]}
    assert plans["essencial"]["is_default"] is True
    assert plans["essencial"]["features"] == {STOCK: False, VIP_CLUB: False}
    assert plans["pro"]["features"] == {STOCK: True, VIP_CLUB: True}
    clinic_row = next(c for c in body["clinics"] if c["id"] == str(clinic_id))
    assert clinic_row["plan_id"] == "essencial"

    # Liga o estoque no Essencial: a clínica passa a ver na hora.
    resp = client.put(
        f"/api/v1/super-admin/plans/essencial/features/{STOCK}", json={"enabled": True}
    )
    assert resp.status_code == 200, resp.text
    _login(user_id)
    assert client.get("/api/v1/plan-features/me").json()["features"][STOCK] is True
    assert client.get("/api/v1/supplies").status_code == 200

    # Passa a clínica para o Pro: Clube VIP liberado também.
    _login(BASELINE_ID)
    resp = client.put(
        f"/api/v1/super-admin/plans/clinics/{clinic_id}", json={"plan_id": "pro"}
    )
    assert resp.status_code == 200, resp.text
    _login(user_id)
    assert client.get("/api/v1/plan-features/me").json()["features"] == {
        STOCK: True,
        VIP_CLUB: True,
    }

    # Plano padrão para clínicas novas.
    _login(BASELINE_ID)
    resp = client.put("/api/v1/super-admin/plans/pro/default")
    assert resp.status_code == 200, resp.text
    defaults = [p["id"] for p in resp.json()["plans"] if p["is_default"]]
    assert defaults == ["pro"]


def test_super_admin_erros_de_plano_e_funcionalidade(client: TestClient):
    _login(BASELINE_ID)
    assert (
        client.put(
            f"/api/v1/super-admin/plans/nao-existe/features/{STOCK}",
            json={"enabled": True},
        ).status_code
        == 404
    )
    assert (
        client.put(
            "/api/v1/super-admin/plans/pro/features/nao-existe", json={"enabled": True}
        ).status_code
        == 404
    )
    assert client.put("/api/v1/super-admin/plans/nao-existe/default").status_code == 404
    assert (
        client.put(
            f"/api/v1/super-admin/plans/clinics/{uuid4()}", json={"plan_id": "pro"}
        ).status_code
        == 404
    )


def test_clinica_que_paga_sai_do_essencial_e_ganha_estoque_e_clube_vip(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    clinic_id, user_id = _clinic_with_admin(None)
    _login(user_id)
    assert client.get("/api/v1/billing/status").json()["plan_id"] == "essencial"

    asaas_sub_id = f"sub_teste_{uuid4().hex[:10]}"
    with unsafe_session_without_tenant("checkout simulado") as session:
        sub = session.scalars(
            select(Subscription).where(Subscription.clinic_id == clinic_id)
        ).one()
        sub.asaas_subscription_id = asaas_sub_id

    secret = "segredo_webhook_teste"
    monkeypatch.setattr(settings, "ASAAS_WEBHOOK_SECRET", secret)
    app.dependency_overrides.clear()
    resp = client.post(
        "/api/v1/billing/webhooks/asaas",
        json={
            "event": "PAYMENT_CONFIRMED",
            "payment": {
                "id": f"pay_{uuid4().hex[:10]}",
                "subscription": asaas_sub_id,
                "paymentDate": datetime.now(UTC).date().isoformat(),
            },
        },
        headers={"asaas-access-token": secret},
    )
    assert resp.status_code == 200, resp.text

    _login(user_id)
    me = client.get("/api/v1/plan-features/me").json()
    assert me["plan_id"] == "pro"
    assert me["features"] == {STOCK: True, VIP_CLUB: True}
    assert client.get("/api/v1/supplies").status_code == 200
