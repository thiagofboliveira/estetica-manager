"""RS-01 (métricas SaaS) e RS-02 (ações sob "Entrar como"), contra o Postgres real."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import tenant_session, unsafe_session_without_tenant
from app.main import app
from app.models.booking import Booking

H = "X-Impersonate-User"
SUPER_ID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _login(client: TestClient, email: str | None = None) -> dict[str, str]:
    token = client.post("/dev/login", json={"email": email} if email else None).json()[
        "access_token"
    ]
    return {"Authorization": f"Bearer {token}"}


def _make_clinic(
    *, sub_status: str | None, cycle: str = "MONTHLY", amount: str = "80.00",
    free_pass: bool = False, with_booking: bool = False, trial_ends_in_days: int = 20,
) -> dict:
    cid, uid = str(uuid4()), str(uuid4())
    email = f"saas-{uid[:8]}@dev.local"
    now = datetime.now(UTC)
    with unsafe_session_without_tenant("teste saas: criar clínica") as s:
        s.execute(
            text(
                "INSERT INTO clinics (id, name, plan, is_active, free_pass, created_at, updated_at)"
                " VALUES (:c, :n, 'standard', true, :fp, now(), now())"
            ),
            {"c": cid, "n": f"Clínica SaaS {cid[:6]}", "fp": free_pass},
        )
        s.execute(
            text(
                "INSERT INTO users (id, name, email, is_active, role, is_superuser, clinic_id,"
                " terms_accepted_at, terms_version, created_at, updated_at)"
                " VALUES (:id, 'Prof SaaS', :email, true, 'professional', false, :c,"
                " now(), '2026-09-v1', now(), now())"
            ),
            {"id": uid, "email": email, "c": cid},
        )
        s.execute(
            text(
                "INSERT INTO professionals (id, user_id, name, timezone, is_active, clinic_id,"
                " slug, weekly_summary_enabled, weekly_summary_token, created_at, updated_at)"
                " VALUES (:id, :id, 'Prof SaaS', 'America/Sao_Paulo', true, :c,"
                " :slug, false, :tok, now(), now())"
            ),
            {"id": uid, "c": cid, "slug": f"saas-{uid[:8]}", "tok": uid.replace("-", "")},
        )
        if sub_status:
            s.execute(
                text(
                    "INSERT INTO subscriptions (id, clinic_id, plan_id, cycle, status, amount,"
                    " trial_started_at, trial_ends_at, created_at, updated_at)"
                    " VALUES (:i, :c, 'pro', :cy, :st, :am, :ts, :te, now(), now())"
                ),
                {
                    "i": str(uuid4()), "c": cid, "cy": cycle, "st": sub_status, "am": amount,
                    "ts": now - timedelta(days=10), "te": now + timedelta(days=trial_ends_in_days),
                },
            )
    if with_booking:
        with tenant_session(uid) as s:  # type: ignore[arg-type]
            s.add(
                Booking(
                    professional_id=uid,
                    patient_name_hint="Fulana",
                    scheduled_at=now + timedelta(days=2),
                )
            )
    return {"clinic_id": cid, "user_id": uid, "email": email}


def _cleanup(c: dict) -> None:
    uid, cid = c["user_id"], c["clinic_id"]
    with unsafe_session_without_tenant("teste saas: limpar") as s:
        s.execute(text("SELECT set_config('app.professional_id', :id, true)"), {"id": uid})
        for table in ("bookings", "patients", "events"):
            s.execute(text(f"DELETE FROM {table} WHERE professional_id = :id"), {"id": uid})
        s.execute(text("DELETE FROM professionals WHERE id = :id"), {"id": uid})
        s.execute(text("DELETE FROM users WHERE id = :id"), {"id": uid})
        s.execute(text("DELETE FROM subscriptions WHERE clinic_id = :c"), {"c": cid})
        s.execute(text("DELETE FROM clinics WHERE id = :c"), {"c": cid})
        s.execute(text("DELETE FROM impersonation_audit WHERE target_id = :id"), {"id": uid})


@pytest.fixture
def clinics():
    made = {
        "yearly": _make_clinic(sub_status="ACTIVE", cycle="YEARLY", amount="600.00", with_booking=True),
        "idle": _make_clinic(sub_status="ACTIVE"),
        "free": _make_clinic(sub_status="ACTIVE", free_pass=True),
        "past_due": _make_clinic(sub_status="PAST_DUE"),
        "trial": _make_clinic(sub_status="TRIALING"),
    }
    yield made
    for c in made.values():
        _cleanup(c)


def _by_id(body: dict) -> dict:
    return {c["clinic_id"]: c for c in body["clinics"]}


def test_metricas_por_clinica_e_total(client, clinics):
    resp = client.get("/api/v1/super-admin/saas-metrics", headers=_login(client))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    rows = _by_id(body)

    yearly = rows[clinics["yearly"]["clinic_id"]]
    assert yearly["subscription_status"] == "ACTIVE"
    assert yearly["mrr"] == "50.00"  # anual 600 / 12, string (I1)
    assert yearly["appointments_30d"] == 1
    assert yearly["sales_30d"] == 0
    assert yearly["last_activity_at"] is not None
    assert yearly["risk_reasons"] == []

    idle = rows[clinics["idle"]["clinic_id"]]
    assert idle["mrr"] == "80.00"
    assert idle["last_activity_at"] is None
    assert idle["risk_reasons"] == ["NO_RECENT_ACTIVITY"]

    free = rows[clinics["free"]["clinic_id"]]
    assert free["subscription_status"] == "FREE_PASS"
    assert free["mrr"] == "0.00"  # passe livre não é receita

    past_due = rows[clinics["past_due"]["clinic_id"]]
    assert past_due["subscription_status"] == "PAST_DUE"
    assert past_due["mrr"] == "0.00"
    assert past_due["risk_reasons"] == ["PAST_DUE"]

    trial = rows[clinics["trial"]["clinic_id"]]
    assert trial["subscription_status"] == "TRIAL"
    assert trial["trial_days_left"] in (19, 20)
    assert trial["risk_reasons"] == []

    # Total fecha com a soma das linhas (Decimal em string, sem float).
    from decimal import Decimal

    assert Decimal(body["totals"]["mrr"]) == sum(Decimal(c["mrr"]) for c in body["clinics"])
    assert body["totals"]["clinics_total"] == len(body["clinics"])
    assert body["totals"]["at_risk_count"] == sum(1 for c in body["clinics"] if c["risk_reasons"])


def test_metricas_recusam_nao_super_admin(client, clinics):
    h = _login(client, clinics["idle"]["email"])
    assert client.get("/api/v1/super-admin/saas-metrics", headers=h).status_code == 403
    assert client.get("/api/v1/super-admin/impersonation-actions", headers=h).status_code == 403


def test_acao_que_muda_dado_sob_impersonacao_e_auditada(client, clinics):
    target = clinics["idle"]["user_id"]
    h = _login(client)
    seg = f"Paciente Sigilosa {uuid4().hex[:6]}"
    created = client.post(
        "/api/v1/patients?token=segredo123", json={"name": seg}, headers={**h, H: target}
    )
    assert created.status_code == 201, created.text
    # Leitura sob impersonação NÃO é registrada.
    assert client.get("/api/v1/patients", headers={**h, H: target}).status_code == 200
    # Sem impersonação, mudança não é registrada.
    client.post("/api/v1/patients", json={"name": "Sem header"}, headers=h)

    resp = client.get("/api/v1/super-admin/impersonation-actions?limit=200", headers=h)
    assert resp.status_code == 200, resp.text
    mine = [a for a in resp.json() if a["target_id"] == target]
    assert len(mine) == 1
    a = mine[0]
    assert a["actor_id"] == SUPER_ID
    assert a["method"] == "POST"
    assert a["path"] == "/api/v1/patients"  # sem query string
    assert a["status_code"] == 201
    assert set(a) == {
        "id",
        "actor_id",
        "actor_name",
        "target_id",
        "target_name",
        "method",
        "path",
        "status_code",
        "created_at",
    }
    # Nomes para a tela montar "Fulano, como Ciclana, cadastrou uma paciente".
    assert a["target_name"] == "Prof SaaS"
    assert isinstance(a["actor_name"], str) and a["actor_name"]
    assert seg not in resp.text and "segredo123" not in resp.text  # sem corpo nem query

    page = client.get("/api/v1/super-admin/impersonation-actions?limit=1", headers=h).json()
    assert len(page) == 1


def test_acao_recusada_sob_impersonacao_registra_o_status(client, clinics):
    target = clinics["idle"]["user_id"]
    h = _login(client)
    bad = client.post("/api/v1/patients", json={"name": ""}, headers={**h, H: target})
    assert bad.status_code == 422
    rows = client.get("/api/v1/super-admin/impersonation-actions?limit=200", headers=h).json()
    assert [a["status_code"] for a in rows if a["target_id"] == target] == [422]


@pytest.fixture
def expired_clinics():
    made = {
        # O caso da Clínica Fabiana: teste vencido, gravado como EXPIRED.
        "expired": _make_clinic(sub_status="EXPIRED", trial_ends_in_days=-30),
        "expired_free": _make_clinic(sub_status="EXPIRED", trial_ends_in_days=-30, free_pass=True),
    }
    yield made
    for c in made.values():
        _cleanup(c)


@pytest.mark.parametrize(
    ("key", "code", "has_access"),
    [("expired", "TRIAL_EXPIRED", False), ("expired_free", "FREE_PASS", True)],
)
def test_todas_as_telas_mostram_o_mesmo_estado(client, expired_clinics, key, code, has_access):
    """Métricas, Clínicas e o painel da clínica (que alimenta o paywall) concordam."""
    target = expired_clinics[key]
    admin = _login(client)

    metrics = _by_id(client.get("/api/v1/super-admin/saas-metrics", headers=admin).json())
    row = metrics[target["clinic_id"]]
    assert (row["subscription_status"], row["has_access"]) == (code, has_access)
    assert row["mrr"] == "0.00"

    listed = {
        c["id"]: c for c in client.get("/api/v1/super-admin/clinics", headers=admin).json()
    }
    clinic = listed[target["clinic_id"]]
    assert (clinic["subscription_status"], clinic["has_access"]) == (code, has_access)

    own = client.get("/api/v1/billing/status", headers=_login(client, target["email"]))
    assert own.status_code == 200, own.text
    body = own.json()
    assert (body["display_status"], body["is_subscription_active"]) == (code, has_access)
