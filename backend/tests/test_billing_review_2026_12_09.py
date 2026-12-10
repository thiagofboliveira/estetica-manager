"""Code review de cobrança (09/12/2026): duplicidade e autorização.

Cada teste falhava antes da correção correspondente.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.domain.billing.pricing import BillingCycle
from app.models.subscription import SubscriptionStatus
from app.schemas.billing import CheckoutIn, CouponValidateOut
from app.services.billing_service import BillingService
from tests.test_billing_checkout_service import _service, _sub

CPF = "24971563792"


def _checkout(svc: BillingService, **kw):
    payload = {"cycle": "MONTHLY", "document": CPF, **kw}
    return svc.checkout(uuid4(), "a@b.com", "Ana", CheckoutIn(**payload))


def _valid(svc: BillingService, final: str = "39.00", ok: bool = True) -> None:
    svc.validate_coupon = lambda code, _cycle: CouponValidateOut(  # type: ignore[method-assign]
        is_valid=ok,
        code=code,
        original_amount="80.00",
        discount_amount="41.00",
        final_amount=final,
        savings_percentage="51.25",
        message="ok" if ok else "Cupom expirado.",
    )


# --- 1. Reassinar depois de cancelar ----------------------------------------


def _canceled_with_paid_period():
    sub = _sub(
        status=SubscriptionStatus.CANCELED,
        asaas_subscription_id="sub_old",
        cycle=BillingCycle.MONTHLY,
    )
    sub.trial_ends_at = datetime.now(UTC) - timedelta(days=60)
    sub.current_period_end = datetime.now(UTC) + timedelta(days=25)
    return sub


def test_reassinar_nao_cobra_de_novo_o_periodo_ja_pago():
    sub = _canceled_with_paid_period()
    svc, _, asaas = _service(sub)
    asaas.list_active_subscriptions.return_value = []
    out = _checkout(svc)
    due = asaas.create_subscription.call_args.kwargs["next_due_date"]
    assert due == sub.current_period_end.date()
    assert out.first_due_date == sub.current_period_end.date().isoformat()


def test_reassinatura_volta_a_ser_cancelavel():
    """Antes: status seguia CANCELED e cancel() retornava cedo, sem chamar o
    Asaas. A cliente era cobrada todo mês sem conseguir parar."""
    sub = _canceled_with_paid_period()
    svc, _, asaas = _service(sub)
    asaas.list_active_subscriptions.return_value = []
    _checkout(svc)
    assert sub.status == SubscriptionStatus.ACTIVE.value

    asaas.cancel_subscription.reset_mock()
    svc.get_status = MagicMock()  # type: ignore[method-assign]
    svc.cancel(uuid4())
    asaas.cancel_subscription.assert_called_once_with("sub_new")


def test_reassinatura_sem_periodo_pago_fica_aguardando_pagamento():
    sub = _canceled_with_paid_period()
    sub.current_period_end = datetime.now(UTC) - timedelta(days=1)
    svc, _, asaas = _service(sub)
    asaas.list_active_subscriptions.return_value = []
    _checkout(svc)
    assert sub.status == SubscriptionStatus.EXPIRED.value


# --- 2. Concorrência: trava de linha -----------------------------------------


def test_checkout_e_cancelamento_travam_a_linha():
    for action in ("checkout", "cancel"):
        sub = _sub(asaas_subscription_id="sub_old")
        svc, _, asaas = _service(sub)
        asaas.list_active_subscriptions.return_value = []
        svc.get_status = MagicMock()  # type: ignore[method-assign]
        if action == "checkout":
            _checkout(svc, cycle="YEARLY")
        else:
            svc.cancel(uuid4())
        svc._sub_repo.get_by_clinic_id.assert_any_call(  # type: ignore[attr-defined]
            svc._sub_repo.get_by_clinic_id.call_args.args[0],  # type: ignore[attr-defined]
            for_update=True,
        )


# --- 3. Órfãs no Asaas --------------------------------------------------------


def test_assinatura_orfa_e_cancelada_e_a_nova_leva_a_referencia():
    sub = _sub(asaas_subscription_id="sub_old")
    svc, _, asaas = _service(sub)
    asaas.list_active_subscriptions.return_value = [
        {"id": "sub_new"},
        {"id": "sub_orfa"},
    ]
    _checkout(svc, cycle="YEARLY")
    assert asaas.create_subscription.call_args.kwargs["external_reference"] == str(sub.id)
    asaas.list_active_subscriptions.assert_called_once_with(str(sub.id))
    cancelled = [c.args[0] for c in asaas.cancel_subscription.call_args_list]
    assert cancelled == ["sub_orfa", "sub_old"]  # órfã antes; a nova fica
    assert sub.asaas_subscription_id == "sub_new"


def test_falha_na_limpeza_desfaz_a_nova_e_preserva_a_anterior():
    sub = _sub(asaas_subscription_id="sub_old")
    svc, _, asaas = _service(sub)
    asaas.list_active_subscriptions.side_effect = RuntimeError("Asaas fora")
    with pytest.raises(RuntimeError):
        _checkout(svc, cycle="YEARLY")
    cancelled = [c.args[0] for c in asaas.cancel_subscription.call_args_list]
    assert cancelled == ["sub_new"]
    assert sub.asaas_subscription_id == "sub_old"


def test_falha_ao_criar_nao_cancela_a_anterior():
    """Antes cancelava a anterior e só então criava; com a criação falhando,
    o retry devolvia como sucesso uma assinatura já cancelada."""
    sub = _sub(asaas_subscription_id="sub_old")
    svc, _, asaas = _service(sub, asaas_error=RuntimeError("timeout"))
    with pytest.raises(RuntimeError):
        _checkout(svc, cycle="YEARLY")
    asaas.cancel_subscription.assert_not_called()
    assert sub.asaas_subscription_id == "sub_old"


# --- 4. Cupom e idempotência --------------------------------------------------


def test_duplo_clique_com_cupom_nao_recria_nem_queima_o_cupom():
    coupon = SimpleNamespace(id=uuid4(), code="FUNDADORA39")
    sub = _sub(cycle=BillingCycle.MONTHLY)
    svc, coupon_repo, asaas = _service(sub, coupon=coupon)
    asaas.list_active_subscriptions.return_value = []
    _valid(svc)
    _checkout(svc, coupon_code="FUNDADORA39")
    _checkout(svc, coupon_code="FUNDADORA39")
    assert asaas.create_subscription.call_count == 1
    assert coupon_repo.increment_redemption.call_count == 1


def test_cupom_inexistente_nao_cobra_preco_cheio_em_silencio():
    svc, _, asaas = _service(_sub(), coupon=None)
    with pytest.raises(ValueError, match="Cupom"):
        _checkout(svc, coupon_code="NAOEXISTE")
    asaas.create_subscription.assert_not_called()


def test_cupom_recusado_nao_cobra_preco_cheio_em_silencio():
    coupon = SimpleNamespace(id=uuid4(), code="VENCIDO")
    svc, coupon_repo, asaas = _service(_sub(), coupon=coupon)
    _valid(svc, ok=False)
    with pytest.raises(ValueError, match="expirado"):
        _checkout(svc, coupon_code="VENCIDO")
    asaas.create_subscription.assert_not_called()
    coupon_repo.increment_redemption.assert_not_called()


# --- 7/8. Período e vencimento --------------------------------------------------


def _webhook_svc(sub):
    repo = MagicMock()
    repo.get_by_asaas_subscription_id.return_value = sub
    return BillingService(repo, MagicMock(), MagicMock(), MagicMock())


def test_received_atrasado_do_cartao_nao_mexe_no_periodo():
    sub = _sub(status=SubscriptionStatus.ACTIVE, cycle=BillingCycle.MONTHLY)
    sub.last_payment_id = None
    sub.current_period_start = None
    svc = _webhook_svc(sub)
    svc.handle_asaas_webhook(
        "PAYMENT_CONFIRMED", {"subscription": "s", "id": "A", "confirmedDate": "2026-11-09"}
    )
    svc.handle_asaas_webhook(
        "PAYMENT_CONFIRMED", {"subscription": "s", "id": "B", "confirmedDate": "2026-12-09"}
    )
    end_b = sub.current_period_end
    # Liquidação de A, ~30 dias depois, com paymentDate = data do crédito.
    svc.handle_asaas_webhook(
        "PAYMENT_RECEIVED",
        {"subscription": "s", "id": "A", "confirmedDate": "2026-11-09", "paymentDate": "2026-12-11"},
    )
    assert sub.current_period_end == end_b


def test_webhook_trava_a_linha():
    sub = _sub(status=SubscriptionStatus.ACTIVE)
    sub.last_payment_id = None
    svc = _webhook_svc(sub)
    svc.handle_asaas_webhook("PAYMENT_OVERDUE", {"subscription": "sub_1"})
    svc._sub_repo.get_by_asaas_subscription_id.assert_called_once_with(  # type: ignore[attr-defined]
        "sub_1", for_update=True
    )


def test_checkout_repetido_nao_devolve_vencimento_no_passado():
    sub = _sub(asaas_subscription_id="sub_1", cycle=BillingCycle.MONTHLY)
    sub.trial_ends_at = datetime.now(UTC) - timedelta(days=80)
    sub.status = SubscriptionStatus.EXPIRED.value
    svc, _, asaas = _service(sub)
    out = _checkout(svc)
    asaas.create_subscription.assert_not_called()
    assert out.first_due_date > datetime.now(UTC).date().isoformat()


# --- Banco real: trava e autorização ------------------------------------------

needs_db = pytest.mark.skipif(
    not settings.DEV_AUTH_SECRET, reason="requer DEV_AUTH_SECRET + Postgres real"
)


def _provision_clinic(roles: list[str]) -> tuple:
    from app.db.session import unsafe_session_without_tenant
    from app.models.clinic import Clinic
    from app.models.professional import Professional
    from app.models.subscription import Subscription
    from app.models.user import User

    clinic_id = uuid4()
    users = []
    with unsafe_session_without_tenant("billing review setup") as s:
        s.add(Clinic(id=clinic_id, name=f"Clínica Review {clinic_id.hex[:4]}"))
        s.flush()
        for role in roles:
            uid = uuid4()
            email = f"rev_{uid.hex[:8]}@example.com"
            s.add(User(id=uid, clinic_id=clinic_id, name="Rev", email=email, role=role, is_active=True))
            users.append((uid, email))
        s.flush()
        for uid, _ in users:
            s.add(
                Professional(
                    id=uid, user_id=uid, clinic_id=clinic_id, name="Rev",
                    timezone="America/Sao_Paulo", is_active=True,
                )
            )
        now = datetime.now(UTC)
        s.add(
            Subscription(
                id=uuid4(), clinic_id=clinic_id, plan_id="pro", cycle=BillingCycle.MONTHLY,
                status=SubscriptionStatus.ACTIVE, amount=Decimal("80.00"),
                trial_started_at=now - timedelta(days=60), trial_ends_at=now - timedelta(days=30),
                asaas_subscription_id=f"sub_rev_{clinic_id.hex[:8]}",
            )
        )
        s.commit()
    return clinic_id, users


def _token(client, email: str) -> dict[str, str]:
    resp = client.post("/dev/login", json={"email": email})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@needs_db
def test_profissional_comum_nao_cancela_nem_troca_o_plano_da_clinica():
    from fastapi.testclient import TestClient

    from app.main import app

    _, users = _provision_clinic(["admin", "user"])
    client = TestClient(app)
    headers = _token(client, users[1][1])
    assert client.post("/api/v1/billing/cancel", headers=headers).status_code == 403
    resp = client.post(
        "/api/v1/billing/checkout", headers=headers, json={"cycle": "YEARLY", "document": CPF}
    )
    assert resp.status_code == 403


@needs_db
def test_autonoma_com_papel_user_continua_podendo_gerir_o_plano():
    """Única profissional da clínica: passa da autorização (chega no 409 de
    'já possui assinatura ativa', regra de negócio, não 403)."""
    from fastapi.testclient import TestClient

    from app.main import app

    _, users = _provision_clinic(["user"])
    client = TestClient(app)
    resp = client.post(
        "/api/v1/billing/checkout",
        headers=_token(client, users[0][1]),
        json={"cycle": "YEARLY", "document": CPF},
    )
    assert resp.status_code == 409


@needs_db
def test_status_diz_quem_pode_gerir_o_plano():
    """CR-48: a tela esconde o checkout de quem receberia 403. O `can_manage`
    do status tem de bater com a regra de `require_billing_manager`."""
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    _, (admin, colega) = _provision_clinic(["admin", "user"])
    _, (autonoma,) = _provision_clinic(["user"])

    def can_manage(email: str) -> bool:
        resp = client.get("/api/v1/billing/status", headers=_token(client, email))
        assert resp.status_code == 200
        return resp.json()["can_manage"]

    assert can_manage(admin[1]) is True
    assert can_manage(colega[1]) is False
    assert can_manage(autonoma[1]) is True


@needs_db
def test_trava_de_linha_real_e_releitura_do_valor_confirmado():
    from app.db.session import unsafe_session_without_tenant
    from app.repositories.subscription_repository import SubscriptionRepository

    clinic_id, _ = _provision_clinic(["admin"])
    with unsafe_session_without_tenant("review: sessão B") as b:
        repo_b = SubscriptionRepository(b)
        stale = repo_b.get_by_clinic_id(clinic_id)
        assert stale is not None

        with unsafe_session_without_tenant("review: sessão A") as a:
            locked = SubscriptionRepository(a).get_by_clinic_id(clinic_id, for_update=True)
            assert locked is not None
            b.execute(text("SET LOCAL lock_timeout = '300ms'"))
            with pytest.raises(OperationalError), b.begin_nested():
                repo_b.get_by_clinic_id(clinic_id, for_update=True)
            locked.asaas_subscription_id = "sub_gravada_por_A"
            a.commit()

        fresh = repo_b.get_by_clinic_id(clinic_id, for_update=True)
        assert fresh is not None
        assert fresh is stale  # mesmo objeto do identity map...
        assert fresh.asaas_subscription_id == "sub_gravada_por_A"  # ...relido


# --- CR-36: cliente reaproveitado recebe o CPF que faltava ---------------------


def test_cliente_existente_sem_cpf_recebe_o_cpf(monkeypatch: pytest.MonkeyPatch):
    """Achado no sandbox: a 1ª tentativa sem CPF criava o cliente sem CPF e,
    daí em diante, o Asaas recusava toda assinatura dela."""
    import httpx

    from app.core.asaas import AsaasClient

    calls: list[tuple[str, str, bytes]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path, request.content))
        if request.method == "GET":
            return httpx.Response(200, json={"data": [{"id": "cus_1", "cpfCnpj": None}]})
        return httpx.Response(200, json={"id": "cus_1"})

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    cid = AsaasClient(api_key="k", base_url="https://asaas.test/v3").create_or_get_customer(
        "Ana", "a@b.com", cpf_cnpj="249.715.637-92"
    )
    assert cid == "cus_1"
    put = [c for c in calls if c[0] == "PUT"]
    assert put and put[0][1].endswith("/customers/cus_1")
    assert b'"cpfCnpj":"24971563792"' in put[0][2].replace(b" ", b"")


@needs_db
def test_webhook_esperando_a_trava_nao_congela_o_servidor(monkeypatch: pytest.MonkeyPatch):
    """Achado no sandbox: o webhook (rota async) esperava a trava do checkout
    DENTRO do event loop; o checkout não conseguia concluir e os dois ficavam
    presos para sempre. Aqui: com a linha travada, o webhook espera e, nesse
    meio-tempo, outra requisição precisa ser atendida."""
    import threading
    import time

    from fastapi.testclient import TestClient

    from app.db.session import unsafe_session_without_tenant
    from app.main import app
    from app.repositories.subscription_repository import SubscriptionRepository

    monkeypatch.setattr(settings, "ASAAS_WEBHOOK_SECRET", "segredo-teste")
    clinic_id, _ = _provision_clinic(["admin"])
    asaas_id = f"sub_rev_{clinic_id.hex[:8]}"
    locked = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        with unsafe_session_without_tenant("review: segura a trava") as s:
            SubscriptionRepository(s).get_by_clinic_id(clinic_id, for_update=True)
            locked.set()
            release.wait(10)
            s.commit()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert locked.wait(5)
    with TestClient(app) as client:
        result: dict[str, int] = {}

        def call_webhook() -> None:
            result["status"] = client.post(
                "/api/v1/billing/webhooks/asaas",
                headers={"asaas-access-token": "segredo-teste"},
                json={"event": "PAYMENT_OVERDUE", "payment": {"subscription": asaas_id}},
            ).status_code

        hook = threading.Thread(target=call_webhook)
        hook.start()
        time.sleep(0.5)  # webhook já está esperando a trava
        t0 = time.monotonic()
        assert client.get("/api/v1/billing/plans").status_code == 200
        elapsed = time.monotonic() - t0
        release.set()
        hook.join(10)
        holder.join(10)
    assert elapsed < 2, f"servidor congelado por {elapsed:.1f}s com o webhook esperando a trava"
    assert result.get("status") == 200


# --- Período pela data de vencimento (achado no sandbox) -----------------------


def _active_sub(cycle=BillingCycle.MONTHLY):
    sub = _sub(status=SubscriptionStatus.TRIALING, cycle=cycle)
    sub.last_payment_id = None
    sub.current_period_start = None
    return sub


def test_pagar_no_trial_nao_encurta_o_periodo():
    """Sandbox: paga em 09/12 a cobrança que vence em 09/01. O período era
    09/12 a 08/01 (tirava o resto do trial e acabava antes da próxima cobrança,
    09/02); é 09/01 a 09/02."""
    sub = _active_sub()
    _webhook_svc(sub).handle_asaas_webhook(
        "PAYMENT_CONFIRMED",
        {"subscription": "s", "id": "p", "dueDate": "2027-01-09", "confirmedDate": "2026-12-09"},
    )
    assert sub.current_period_start == datetime(2027, 1, 9, tzinfo=UTC)
    assert sub.current_period_end == datetime(2027, 2, 9, tzinfo=UTC)


def test_anual_fecha_com_a_proxima_cobranca_do_asaas():
    """Antes: 30 x 12 = 360 dias, cinco dias antes da cobrança seguinte."""
    sub = _active_sub(cycle=BillingCycle.YEARLY)
    _webhook_svc(sub).handle_asaas_webhook(
        "PAYMENT_CONFIRMED", {"subscription": "s", "id": "p", "dueDate": "2027-01-09"}
    )
    assert sub.current_period_end == datetime(2028, 1, 9, tzinfo=UTC)


def test_mes_de_calendario_no_fim_do_mes():
    sub = _active_sub()
    _webhook_svc(sub).handle_asaas_webhook(
        "PAYMENT_CONFIRMED", {"subscription": "s", "id": "p", "dueDate": "2027-01-31"}
    )
    assert sub.current_period_end == datetime(2027, 2, 28, tzinfo=UTC)
