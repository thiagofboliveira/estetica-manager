"""RB-10: passe livre — clínica concedida à mão pelo Super Admin não precisa pagar."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.domain.billing.pricing import BillingCycle
from app.main import app
from app.models.subscription import SubscriptionStatus
from app.services.billing_service import BillingService


def _service(free_pass: bool) -> BillingService:
    sub = SimpleNamespace(
        status=SubscriptionStatus.TRIALING,
        plan_id="pro",
        cycle=BillingCycle.MONTHLY,
        amount=Decimal("80.00"),
        trial_started_at=datetime.now(UTC) - timedelta(days=40),
        trial_ends_at=datetime.now(UTC) - timedelta(days=26),  # teste vencido
        current_period_start=None,
        current_period_end=None,
        invoice_url=None,
    )
    sub_repo, coupon_repo, clinic_repo = (MagicMock() for _ in range(3))
    sub_repo.get_by_clinic_id.return_value = sub
    clinic_repo.get_by_id.return_value = SimpleNamespace(id=uuid4(), free_pass=free_pass)
    return BillingService(
        subscription_repo=sub_repo, coupon_repo=coupon_repo, clinic_repo=clinic_repo
    )


def test_teste_vencido_sem_passe_livre_fica_inativo() -> None:
    out = _service(free_pass=False).get_status(uuid4())
    assert out.is_subscription_active is False
    assert out.is_free_pass is False


def test_passe_livre_mantem_acesso_mesmo_com_teste_vencido() -> None:
    out = _service(free_pass=True).get_status(uuid4())
    assert out.is_subscription_active is True
    assert out.is_free_pass is True


def test_super_admin_concede_e_retira_passe_livre() -> None:
    client = TestClient(app)
    h = {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}
    created = client.post(
        "/api/v1/super-admin/clinics",
        json={"name": f"Clínica Passe {uuid4().hex[:6]}", "free_pass": True},
        headers=h,
    )
    assert created.status_code == 201, created.text
    cid = created.json()["id"]
    assert created.json()["free_pass"] is True

    listed = client.get("/api/v1/super-admin/clinics", headers=h).json()
    assert next(c for c in listed if c["id"] == cid)["free_pass"] is True

    revoked = client.put(
        f"/api/v1/super-admin/clinics/{cid}", json={"free_pass": False}, headers=h
    )
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["free_pass"] is False
    # PUT sem o campo não mexe no passe.
    again = client.put(f"/api/v1/super-admin/clinics/{cid}", json={"name": "Outro Nome"}, headers=h)
    assert again.json()["free_pass"] is False
