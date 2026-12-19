"""Checkout: assinatura única, cupom reservado/devolvido, cancelamento da anterior."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.domain.billing.pricing import BillingCycle
from app.models.subscription import SubscriptionStatus
from app.schemas.billing import CheckoutIn, CouponValidateOut
from app.services.billing_service import BillingService


def _sub(
    status=SubscriptionStatus.TRIALING,
    asaas_subscription_id=None,
    cycle=BillingCycle.QUARTERLY,
    payment_method="UNDEFINED",
    plan_id="pro",
):
    return SimpleNamespace(
        id=uuid4(),
        plan_id=plan_id,
        status=status,
        cycle=cycle,
        payment_method=payment_method,
        amount=Decimal("97.00"),
        trial_ends_at=datetime.now(UTC) + timedelta(days=5),
        asaas_subscription_id=asaas_subscription_id,
        current_period_end=None,
        last_payment_id=None,
        pix_qrcode_payload=None,
        invoice_url=None,
        discounted_charges_left=None,
    )


def _service(sub, coupon=None, reserve_ok=True, asaas_error: Exception | None = None):
    sub_repo, coupon_repo, clinic_repo, asaas = (MagicMock() for _ in range(4))
    sub_repo.get_by_clinic_id.return_value = sub
    clinic_repo.get_by_id.return_value = SimpleNamespace(
        name="Clínica", document="123", phone="11999999999", free_pass=False
    )
    coupon_repo.get_by_code.return_value = coupon
    coupon_repo.increment_redemption.return_value = reserve_ok
    asaas.create_or_get_customer.return_value = "cus_1"
    if asaas_error:
        asaas.create_subscription.side_effect = asaas_error
    else:
        asaas.create_subscription.return_value = {"id": "sub_new", "invoiceUrl": "http://x"}
    svc = BillingService(sub_repo, coupon_repo, clinic_repo, asaas)
    return svc, coupon_repo, asaas


def _valid_coupon(svc: BillingService, final="60.00"):
    svc.validate_coupon = lambda code, cycle: CouponValidateOut(  # type: ignore[method-assign]
        is_valid=True,
        code=code,
        original_amount="80.00",
        discount_amount="20.00",
        final_amount=final,
        savings_percentage="25.00",
    )


def _checkout(svc, **kw):
    return svc.checkout(
        uuid4(), "a@b.com", "Ana", CheckoutIn(cycle=BillingCycle.MONTHLY, **kw)
    )


def test_assinatura_ativa_nao_permite_novo_checkout():
    svc, _, asaas = _service(_sub(status=SubscriptionStatus.ACTIVE))
    with pytest.raises(ValueError, match="ativa"):
        _checkout(svc)
    asaas.create_subscription.assert_not_called()


def test_checkout_cancela_a_anterior_so_depois_do_commit():
    """Cancelar antes do commit deixa o webhook do Asaas marcar a nova como CANCELED."""
    svc, _, asaas = _service(_sub(asaas_subscription_id="sub_old"))
    out = _checkout(svc)
    asaas.create_subscription.assert_called_once()
    asaas.cancel_subscription.assert_not_called()
    svc._sub_repo.run_after_commit.assert_called_once()
    svc._sub_repo.run_after_commit.call_args[0][0]()  # simula o commit
    asaas.cancel_subscription.assert_called_once_with("sub_old")
    assert out.status


def test_falha_ao_cancelar_a_anterior_nao_derruba_o_checkout():
    svc, _, asaas = _service(_sub(asaas_subscription_id="sub_old"))
    asaas.cancel_subscription.side_effect = RuntimeError("asaas fora")
    _checkout(svc)
    svc._sub_repo.run_after_commit.call_args[0][0]()  # não levanta


def test_mesmo_pedido_repetido_devolve_a_pendente_sem_tocar_no_asaas():
    """Duplo clique no mesmo ciclo e forma de pagamento: nada novo no Asaas."""
    sub = _sub(asaas_subscription_id="sub_old", cycle=BillingCycle.MONTHLY)
    svc, _, asaas = _service(sub)
    out = _checkout(svc)
    asaas.cancel_subscription.assert_not_called()
    asaas.create_subscription.assert_not_called()
    assert out.subscription_id == str(sub.id)


def test_primeiro_checkout_nao_cancela_nada():
    svc, _, asaas = _service(_sub())
    _checkout(svc)
    asaas.cancel_subscription.assert_not_called()


def test_cupom_reservado_e_cobrado_com_desconto():
    svc, coupon_repo, asaas = _service(_sub(), coupon=SimpleNamespace(id=uuid4(), duration_charges=None))
    _valid_coupon(svc)
    out = _checkout(svc, coupon_code="PROMO")
    coupon_repo.increment_redemption.assert_called_once()
    coupon_repo.release_redemption.assert_not_called()
    assert out.amount == "60.00"
    assert asaas.create_subscription.call_args.kwargs["value"] == Decimal("60.00")


def test_cupom_esgotado_recusa_sem_chamar_asaas():
    svc, coupon_repo, asaas = _service(
        _sub(), coupon=SimpleNamespace(id=uuid4(), duration_charges=None), reserve_ok=False
    )
    _valid_coupon(svc)
    with pytest.raises(ValueError, match="limite de usos"):
        _checkout(svc, coupon_code="PROMO")
    asaas.create_or_get_customer.assert_not_called()
    coupon_repo.release_redemption.assert_not_called()


def test_falha_no_asaas_devolve_o_cupom():
    coupon = SimpleNamespace(id=uuid4(), duration_charges=None)
    svc, coupon_repo, _ = _service(
        _sub(), coupon=coupon, asaas_error=RuntimeError("asaas fora")
    )
    _valid_coupon(svc)
    with pytest.raises(RuntimeError):
        _checkout(svc, coupon_code="PROMO")
    coupon_repo.release_redemption.assert_called_once_with(coupon.id)


# --- Trial preguiçoso: base do paywall (CR-20) --------------------------------


def _svc_sem_assinatura(clinic_created_at):
    sub_repo, coupon_repo, clinic_repo = MagicMock(), MagicMock(), MagicMock()
    sub_repo.get_by_clinic_id.return_value = None
    sub_repo.add.side_effect = lambda s: s
    clinic_repo.get_by_id.return_value = SimpleNamespace(created_at=clinic_created_at, free_pass=False)
    return BillingService(sub_repo, coupon_repo, clinic_repo, MagicMock()), sub_repo


def test_clinica_nova_sem_linha_ganha_trial_de_14_dias():
    svc, sub_repo = _svc_sem_assinatura(datetime.now(UTC) - timedelta(days=1))
    out = svc.get_status(uuid4())
    sub_repo.add.assert_called_once()
    assert out.is_subscription_active is True


def test_clinica_com_mais_de_14_dias_sem_pagar_nasce_expirada():
    svc, _ = _svc_sem_assinatura(datetime.now(UTC) - timedelta(days=30))
    out = svc.get_status(uuid4())
    assert out.is_subscription_active is False


# --- Prontidão para produção ---------------------------------------------------


def test_asaas_sem_chave_em_producao_falha_fechado(monkeypatch: pytest.MonkeyPatch):
    from app.core.asaas import AsaasClient, AsaasError
    from app.core.config import settings

    monkeypatch.setattr(settings, "ENV", "production")
    client = AsaasClient(api_key="")
    with pytest.raises(AsaasError):
        client.create_or_get_customer("Ana", "a@b.com")
    with pytest.raises(AsaasError):
        client.create_subscription(
            "cus_1", Decimal("80.00"), BillingCycle.MONTHLY, datetime.now(UTC).date()
        )


def test_asaas_sem_chave_em_desenvolvimento_usa_mock(monkeypatch: pytest.MonkeyPatch):
    from app.core.asaas import AsaasClient
    from app.core.config import settings

    monkeypatch.setattr(settings, "ENV", "development")
    assert AsaasClient(api_key="").create_or_get_customer("Ana", "a@b.com").startswith("cus_mock_")


def test_webhook_com_assinatura_desconhecida_nao_mexe_na_atual_via_cliente():
    """Evento da assinatura antiga (cancelada na troca de ciclo) não pode
    cancelar a assinatura nova só porque o cliente Asaas é o mesmo."""
    sub_repo = MagicMock()
    sub_repo.get_by_asaas_subscription_id.return_value = None
    atual = _sub()
    sub_repo.get_by_asaas_customer_id.return_value = atual
    svc = BillingService(sub_repo, MagicMock(), MagicMock(), MagicMock())
    svc.handle_asaas_webhook(
        "PAYMENT_REFUNDED", {"subscription": "sub_antiga", "customer": "cus_1"}
    )
    assert atual.status == SubscriptionStatus.TRIALING
    sub_repo.get_by_asaas_customer_id.assert_not_called()


def test_webhook_de_assinatura_deletada_chega_ao_servico(monkeypatch: pytest.MonkeyPatch):
    """SUBSCRIPTION_DELETED traz o objeto em "subscription", não em "payment"."""
    from fastapi.testclient import TestClient

    from app.core.config import settings
    from app.main import app
    from app.services import billing_service

    seen = {}
    monkeypatch.setattr(settings, "ASAAS_WEBHOOK_SECRET", "s3cret")
    monkeypatch.setattr(
        billing_service.BillingService,
        "handle_asaas_webhook",
        lambda self, event, payment: seen.update(event=event, payment=payment),
    )
    resp = TestClient(app).post(
        "/api/v1/billing/webhooks/asaas",
        headers={"asaas-access-token": "s3cret"},
        json={"event": "SUBSCRIPTION_DELETED", "subscription": {"id": "sub_9", "customer": "cus_9"}},
    )
    assert resp.status_code == 200
    assert seen["payment"] == {"subscription": "sub_9", "customer": "cus_9"}


# --- Cancelamento pela cliente (CR-34) -----------------------------------------


def _svc_cancel(sub):
    sub_repo, clinic_repo, asaas = MagicMock(), MagicMock(), MagicMock()
    sub_repo.get_by_clinic_id.return_value = sub
    sub.plan_id, sub.cycle, sub.amount = "pro", BillingCycle.MONTHLY, Decimal("80.00")
    sub.trial_started_at = datetime.now(UTC) - timedelta(days=20)
    sub.current_period_start = None
    sub.current_period_end = None
    return BillingService(sub_repo, MagicMock(), clinic_repo, asaas), asaas


def test_cancelar_ativa_mantem_acesso_ate_o_fim_do_periodo_pago():
    sub = _sub(status=SubscriptionStatus.ACTIVE, asaas_subscription_id="sub_1")
    sub.trial_ends_at = datetime.now(UTC) - timedelta(days=10)
    svc, asaas = _svc_cancel(sub)
    sub.current_period_end = datetime.now(UTC) + timedelta(days=12)
    out = svc.cancel(uuid4())
    asaas.cancel_subscription.assert_called_once_with("sub_1")
    assert out.status == "CANCELED"
    assert out.is_subscription_active is True


def test_cancelada_sem_periodo_restante_perde_acesso():
    sub = _sub(status=SubscriptionStatus.ACTIVE, asaas_subscription_id="sub_1")
    sub.trial_ends_at = datetime.now(UTC) - timedelta(days=10)
    svc, _ = _svc_cancel(sub)
    sub.current_period_end = datetime.now(UTC) - timedelta(days=1)
    assert svc.cancel(uuid4()).is_subscription_active is False


def test_cancelar_em_trial_desfaz_so_a_cobranca_e_mantem_o_trial():
    sub = _sub(status=SubscriptionStatus.TRIALING, asaas_subscription_id="sub_1")
    svc, asaas = _svc_cancel(sub)
    out = svc.cancel(uuid4())
    asaas.cancel_subscription.assert_called_once_with("sub_1")
    assert sub.asaas_subscription_id is None
    assert out.status == "TRIALING"
    assert out.is_subscription_active is True


def test_cancelar_sem_assinatura_e_recusado():
    svc, asaas = _svc_cancel(_sub(status=SubscriptionStatus.TRIALING))
    with pytest.raises(ValueError):
        svc.cancel(uuid4())
    asaas.cancel_subscription.assert_not_called()


def test_cancelar_duas_vezes_nao_chama_o_asaas_de_novo():
    sub = _sub(status=SubscriptionStatus.CANCELED, asaas_subscription_id="sub_1")
    svc, asaas = _svc_cancel(sub)
    svc.cancel(uuid4())
    asaas.cancel_subscription.assert_not_called()


def test_estorno_encerra_o_acesso_na_hora():
    sub = _sub(status=SubscriptionStatus.ACTIVE, asaas_subscription_id="sub_1")
    sub_repo = MagicMock()
    sub_repo.get_by_asaas_subscription_id.return_value = sub
    sub.current_period_end = datetime.now(UTC) + timedelta(days=20)
    BillingService(sub_repo, MagicMock(), MagicMock(), MagicMock()).handle_asaas_webhook(
        "PAYMENT_REFUNDED", {"subscription": "sub_1"}
    )
    assert sub.status == "CANCELED"
    assert sub.current_period_end <= datetime.now(UTC)


# --- Webhook robusto (CR-35) ---------------------------------------------------


def _webhook(sub, event, payload=None):
    sub_repo, asaas = MagicMock(), MagicMock()
    sub_repo.get_by_asaas_subscription_id.return_value = sub
    svc = BillingService(sub_repo, MagicMock(), MagicMock(), asaas)
    svc.handle_asaas_webhook(event, {"subscription": "sub_1", **(payload or {})})
    return asaas


def _ativa(period_end):
    sub = _sub(status=SubscriptionStatus.ACTIVE, asaas_subscription_id="sub_1")
    sub.cycle = BillingCycle.MONTHLY
    sub.current_period_end = period_end
    return sub


def test_confirmacao_reenviada_e_idempotente():
    sub = _ativa(None)
    _webhook(sub, "PAYMENT_CONFIRMED", {"paymentDate": "2026-12-01"})
    first = (sub.current_period_start, sub.current_period_end)
    _webhook(sub, "PAYMENT_CONFIRMED", {"paymentDate": "2026-12-01"})
    assert (sub.current_period_start, sub.current_period_end) == first
    assert sub.current_period_end - sub.current_period_start == timedelta(days=30)


def test_overdue_atrasado_nao_rebaixa_quem_ja_pagou():
    sub = _ativa(datetime.now(UTC) + timedelta(days=20))
    _webhook(sub, "PAYMENT_OVERDUE")
    assert sub.status == SubscriptionStatus.ACTIVE


def test_overdue_com_periodo_vencido_rebaixa_para_past_due():
    sub = _ativa(datetime.now(UTC) - timedelta(days=1))
    _webhook(sub, "PAYMENT_OVERDUE")
    assert sub.status == "PAST_DUE"


def test_overdue_nao_reativa_nem_rebaixa_cancelada():
    sub = _sub(status=SubscriptionStatus.CANCELED, asaas_subscription_id="sub_1")
    _webhook(sub, "PAYMENT_OVERDUE")
    assert sub.status == SubscriptionStatus.CANCELED


def test_pagamento_de_cancelada_estende_periodo_sem_reativar():
    sub = _sub(status=SubscriptionStatus.CANCELED, asaas_subscription_id="sub_1")
    sub.cycle = BillingCycle.MONTHLY
    _webhook(sub, "PAYMENT_RECEIVED")
    assert sub.status == SubscriptionStatus.CANCELED
    assert sub.current_period_end is not None


@pytest.mark.parametrize("event", ["PAYMENT_CHARGEBACK_REQUESTED", "PAYMENT_CHARGEBACK_DISPUTE"])
def test_chargeback_encerra_acesso_e_cancela_cobrancas(event):
    sub = _ativa(datetime.now(UTC) + timedelta(days=20))
    asaas = _webhook(sub, event)
    assert sub.status == "CANCELED"
    assert sub.current_period_end <= datetime.now(UTC)
    asaas.cancel_subscription.assert_called_once_with("sub_1")


def test_falha_ao_cancelar_no_asaas_nao_derruba_o_webhook():
    sub = _ativa(datetime.now(UTC) + timedelta(days=20))
    sub_repo, asaas = MagicMock(), MagicMock()
    sub_repo.get_by_asaas_subscription_id.return_value = sub
    asaas.cancel_subscription.side_effect = RuntimeError("asaas fora")
    BillingService(sub_repo, MagicMock(), MagicMock(), asaas).handle_asaas_webhook(
        "PAYMENT_CHARGEBACK_REQUESTED", {"subscription": "sub_1"}
    )
    assert sub.status == "CANCELED"


def test_payment_deleted_nao_tem_efeito():
    sub = _ativa(datetime.now(UTC) + timedelta(days=20))
    _webhook(sub, "PAYMENT_DELETED")
    assert sub.status == SubscriptionStatus.ACTIVE


def test_past_due_tem_tolerancia_de_2_dias():
    def status_com_vencimento(dias_atras):
        sub = _sub(status=SubscriptionStatus.PAST_DUE)
        sub.trial_ends_at = datetime.now(UTC) - timedelta(days=60)
        sub.cycle, sub.plan_id, sub.amount = BillingCycle.MONTHLY, "pro", Decimal("80.00")
        sub.trial_started_at = sub.trial_ends_at - timedelta(days=14)
        sub.current_period_start = None
        sub.current_period_end = datetime.now(UTC) - timedelta(days=dias_atras)
        repo = MagicMock()
        repo.get_by_clinic_id.return_value = sub
        return BillingService(repo, MagicMock(), MagicMock(), MagicMock()).get_status(uuid4())

    assert status_com_vencimento(1).is_subscription_active is True
    assert status_com_vencimento(3).is_subscription_active is False


def test_status_inadimplente_expoe_prazo_do_acesso_e_link_da_fatura():
    sub = _sub(status=SubscriptionStatus.PAST_DUE)
    sub.trial_ends_at = datetime.now(UTC) - timedelta(days=60)
    sub.cycle, sub.plan_id, sub.amount = BillingCycle.MONTHLY, "pro", Decimal("80.00")
    sub.trial_started_at = sub.trial_ends_at - timedelta(days=14)
    sub.current_period_start = None
    sub.current_period_end = datetime.now(UTC) - timedelta(hours=6)
    sub.invoice_url = "https://www.asaas.com/i/renovacao"
    repo = MagicMock()
    repo.get_by_clinic_id.return_value = sub
    out = BillingService(repo, MagicMock(), MagicMock(), MagicMock()).get_status(uuid4())
    assert out.display_status == "PAST_DUE"
    assert out.access_until == sub.current_period_end + timedelta(days=2)
    assert out.invoice_url == "https://www.asaas.com/i/renovacao"


def test_status_de_quem_esta_em_dia_nao_tem_prazo_de_tolerancia():
    sub = _ativa(datetime.now(UTC) + timedelta(days=20))
    sub.trial_ends_at = datetime.now(UTC) - timedelta(days=10)
    sub.trial_started_at = sub.trial_ends_at - timedelta(days=30)
    sub.plan_id, sub.amount, sub.current_period_start = "pro", Decimal("80.00"), None
    repo = MagicMock()
    repo.get_by_clinic_id.return_value = sub
    out = BillingService(repo, MagicMock(), MagicMock(), MagicMock()).get_status(uuid4())
    assert out.display_status == "ACTIVE"
    assert out.access_until is None


def test_clinica_nova_ganha_30_dias_de_teste():
    """PV-07: com ~10 atendimentos/mês, 14 dias não fecham um ciclo de uso."""
    svc, _, _ = _service(None)
    criada = datetime.now(UTC) - timedelta(days=1)
    svc._clinic_repo.get_by_id.return_value = SimpleNamespace(created_at=criada, free_pass=False)
    svc._sub_repo.add.side_effect = lambda s: s
    sub = svc.get_or_create_subscription(uuid4())
    assert sub.trial_ends_at - sub.trial_started_at == timedelta(days=30)
    assert sub.status == SubscriptionStatus.TRIALING


# --- Plano depois do pagamento ---------------------------------------------------
# Clínica nova começa o teste no plano padrão (Essencial), mas o checkout cobra o
# preço do Pro: o pagamento confirmado tem de deixá-la no Pro.


@pytest.mark.parametrize("event", ["PAYMENT_CONFIRMED", "PAYMENT_RECEIVED"])
def test_pagamento_confirmado_leva_a_clinica_para_o_plano_pago(event):
    sub = _sub(asaas_subscription_id="sub_1", plan_id="essencial", cycle=BillingCycle.MONTHLY)
    _webhook(sub, event, {"id": "pay_1", "paymentDate": "2026-12-01"})
    assert sub.plan_id == "pro"
    assert sub.status == "ACTIVE"


def test_pagamento_de_quem_ja_esta_no_pro_nao_muda_nada_alem_do_periodo():
    sub = _sub(asaas_subscription_id="sub_1", plan_id="pro", cycle=BillingCycle.MONTHLY)
    _webhook(sub, "PAYMENT_CONFIRMED", {"id": "pay_1", "paymentDate": "2026-12-01"})
    assert sub.plan_id == "pro"


@pytest.mark.parametrize(
    "event", ["PAYMENT_OVERDUE", "PAYMENT_DELETED", "SUBSCRIPTION_DELETED", "PAYMENT_REFUNDED"]
)
def test_eventos_sem_pagamento_nao_mudam_o_plano(event):
    sub = _sub(asaas_subscription_id="sub_1", plan_id="essencial")
    _webhook(sub, event)
    assert sub.plan_id == "essencial"


def test_checkout_cobra_o_pro_mas_nao_troca_o_plano_antes_de_pagar():
    sub = _sub(plan_id="essencial")
    svc, _, asaas = _service(sub)
    _checkout(svc)
    kwargs = asaas.create_subscription.call_args.kwargs
    assert kwargs["value"] == Decimal("80.00")
    assert kwargs["description"].startswith("Lumina Pro")
    assert sub.plan_id == "essencial"


def test_checkout_busca_o_link_de_pagamento_na_primeira_cobranca():
    """O Asaas não devolve invoiceUrl na assinatura; o link vem da cobrança."""
    sub = _sub()
    svc, _, asaas = _service(sub)
    asaas.create_subscription.return_value = {"id": "sub_new"}
    asaas.get_subscription_payments.return_value = [{"invoiceUrl": "https://pay/abc"}]
    out = _checkout(svc)
    assert out.invoice_url == "https://pay/abc"
    assert sub.invoice_url == "https://pay/abc"
    asaas.get_subscription_payments.assert_called_once_with("sub_new")


def test_checkout_sem_cobranca_ainda_nao_quebra():
    svc, _, asaas = _service(_sub())
    asaas.create_subscription.return_value = {"id": "sub_new"}
    asaas.get_subscription_payments.side_effect = RuntimeError("fora do ar")
    assert _checkout(svc).invoice_url is None


def test_retry_sem_link_tenta_buscar_a_cobranca_de_novo():
    sub = _sub(
        asaas_subscription_id="sub_old",
        cycle=BillingCycle.MONTHLY,
        payment_method="CREDIT_CARD",
    )
    svc, _, asaas = _service(sub)
    asaas.get_subscription_payments.return_value = [{"invoiceUrl": "https://pay/xyz"}]
    out = _checkout(svc, billing_type="CREDIT_CARD")
    assert out.invoice_url == "https://pay/xyz"
    asaas.create_subscription.assert_not_called()


def test_payment_created_guarda_o_link_de_pagamento():
    sub = _sub(asaas_subscription_id="sub_1")
    svc, _, _ = _service(sub)
    svc._sub_repo.get_by_asaas_subscription_id.return_value = sub
    svc.handle_asaas_webhook(
        "PAYMENT_CREATED", {"subscription": "sub_1", "invoiceUrl": "https://pay/new"}
    )
    assert sub.invoice_url == "https://pay/new"
    assert sub.status == SubscriptionStatus.TRIALING


def test_payment_created_nao_mexe_em_assinatura_cancelada():
    sub = _sub(status=SubscriptionStatus.CANCELED, asaas_subscription_id="sub_1")
    svc, _, _ = _service(sub)
    svc._sub_repo.get_by_asaas_subscription_id.return_value = sub
    svc.handle_asaas_webhook(
        "PAYMENT_CREATED", {"subscription": "sub_1", "invoiceUrl": "https://pay/new"}
    )
    assert sub.invoice_url is None


def test_run_after_commit_roda_so_depois_do_commit_e_uma_vez():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.repositories.subscription_repository import SubscriptionRepository

    chamadas: list[int] = []
    with Session(create_engine("sqlite://")) as session:
        repo = SubscriptionRepository(session)
        repo.run_after_commit(lambda: chamadas.append(1))
        session.execute(text("select 1"))
        assert chamadas == []
        session.commit()
        assert chamadas == [1]
        session.commit()
        assert chamadas == [1]


def test_run_after_commit_nao_roda_se_a_transacao_for_desfeita():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.repositories.subscription_repository import SubscriptionRepository

    chamadas: list[int] = []
    with Session(create_engine("sqlite://")) as session:
        SubscriptionRepository(session).run_after_commit(lambda: chamadas.append(1))
        session.execute(text("select 1"))
        session.rollback()
    assert chamadas == []


def test_recontratar_com_periodo_pago_restante_cobra_so_no_fim_do_periodo():
    sub = _sub(status=SubscriptionStatus.CANCELED, asaas_subscription_id="sub_old")
    sub.trial_ends_at = datetime.now(UTC) - timedelta(days=60)
    sub.current_period_end = datetime.now(UTC) + timedelta(days=20)
    svc, _, asaas = _service(sub)
    out = _checkout(svc)
    due = asaas.create_subscription.call_args.kwargs["next_due_date"]
    assert due == sub.current_period_end.date()
    assert out.first_due_date == due.isoformat()
    assert out.is_trial_included  # tela diz "até lá você não paga nada"


def test_recontratar_sem_periodo_pago_vence_amanha():
    sub = _sub(status=SubscriptionStatus.CANCELED)
    sub.trial_ends_at = datetime.now(UTC) - timedelta(days=60)
    sub.current_period_end = datetime.now(UTC) - timedelta(days=1)
    svc, _, asaas = _service(sub)
    out = _checkout(svc)
    due = asaas.create_subscription.call_args.kwargs["next_due_date"]
    assert due == (datetime.now(UTC) + timedelta(days=1)).date()
    assert not out.is_trial_included


# --- Cupom com duração: o desconto acaba e o preço volta ao cheio ---------------


def _webhook_apos_commit(sub, event, payload=None):
    """Como _webhook, mas executa o que ficou para depois do commit."""
    sub_repo, asaas = MagicMock(), MagicMock()
    sub_repo.get_by_asaas_subscription_id.return_value = sub
    sub_repo.run_after_commit.side_effect = lambda fn: fn()
    svc = BillingService(sub_repo, MagicMock(), MagicMock(), asaas)
    svc.handle_asaas_webhook(event, {"subscription": "sub_1", **(payload or {})})
    return asaas


def _com_desconto(restantes, status=SubscriptionStatus.TRIALING):
    sub = _sub(status=status, asaas_subscription_id="sub_1", cycle=BillingCycle.MONTHLY)
    sub.amount = Decimal("5.00")
    sub.discounted_charges_left = restantes
    return sub


def test_checkout_com_cupom_de_duracao_grava_quantas_cobrancas_tem_desconto():
    svc, _, _ = _service(_sub(), coupon=SimpleNamespace(id=uuid4(), duration_charges=3))
    _valid_coupon(svc)
    _checkout(svc, coupon_code="PROMO")
    assert svc._sub_repo.get_by_clinic_id.return_value.discounted_charges_left == 3


def test_checkout_com_cupom_permanente_ou_sem_cupom_nao_tem_prazo():
    sub = _sub()
    sub.discounted_charges_left = 2  # sobra de um cupom anterior
    svc, _, _ = _service(sub, coupon=SimpleNamespace(id=uuid4(), duration_charges=None))
    _valid_coupon(svc)
    _checkout(svc, coupon_code="PROMO")
    assert sub.discounted_charges_left is None

    sub = _sub()
    sub.discounted_charges_left = 2
    svc, _, _ = _service(sub)
    _checkout(svc)
    assert sub.discounted_charges_left is None


def test_primeira_cobranca_paga_volta_ao_preco_cheio_no_asaas():
    sub = _com_desconto(1)
    asaas = _webhook_apos_commit(sub, "PAYMENT_CONFIRMED", {"id": "pay_1", "paymentDate": "2026-12-01"})
    assert sub.discounted_charges_left == 0
    assert sub.amount == Decimal("80.00")
    asaas.update_subscription_value.assert_called_once_with("sub_1", Decimal("80.00"))


def test_desconto_por_varias_cobrancas_so_volta_ao_cheio_na_ultima():
    sub = _com_desconto(3)
    asaas = _webhook_apos_commit(sub, "PAYMENT_CONFIRMED", {"id": "pay_1", "paymentDate": "2026-12-01"})
    assert sub.discounted_charges_left == 2
    assert sub.amount == Decimal("5.00")
    asaas.update_subscription_value.assert_not_called()


def test_cupom_permanente_nunca_mexe_no_valor():
    sub = _com_desconto(None)
    asaas = _webhook_apos_commit(sub, "PAYMENT_CONFIRMED", {"id": "pay_1", "paymentDate": "2026-12-01"})
    assert sub.discounted_charges_left is None
    assert sub.amount == Decimal("5.00")
    asaas.update_subscription_value.assert_not_called()


def test_webhook_repetido_nao_gasta_duas_cobrancas_com_desconto():
    sub = _com_desconto(2)
    payload = {"id": "pay_1", "paymentDate": "2026-12-01"}
    _webhook_apos_commit(sub, "PAYMENT_CONFIRMED", payload)
    _webhook_apos_commit(sub, "PAYMENT_RECEIVED", payload)
    assert sub.discounted_charges_left == 1


def test_falha_ao_voltar_ao_preco_cheio_nao_derruba_o_webhook():
    sub = _com_desconto(1)
    sub_repo, asaas = MagicMock(), MagicMock()
    sub_repo.get_by_asaas_subscription_id.return_value = sub
    sub_repo.run_after_commit.side_effect = lambda fn: fn()
    asaas.update_subscription_value.side_effect = RuntimeError("asaas fora")
    svc = BillingService(sub_repo, MagicMock(), MagicMock(), asaas)
    svc.handle_asaas_webhook(
        "PAYMENT_CONFIRMED", {"subscription": "sub_1", "id": "pay_1", "paymentDate": "2026-12-01"}
    )
    assert sub.status == "ACTIVE"
    assert sub.discounted_charges_left == 0


def test_assinatura_cancelada_nao_chama_o_asaas_para_mudar_o_valor():
    sub = _com_desconto(1, status=SubscriptionStatus.CANCELED)
    asaas = _webhook_apos_commit(sub, "PAYMENT_CONFIRMED", {"id": "pay_1", "paymentDate": "2026-12-01"})
    asaas.update_subscription_value.assert_not_called()


def test_validar_cupom_informa_por_quantas_cobrancas_vale():
    coupon = SimpleNamespace(
        code="TESTE",
        discount_type="FIXED",
        discount_value=Decimal("20.00"),
        is_active=True,
        valid_from=None,
        valid_until=None,
        max_redemptions=None,
        times_redeemed=0,
        allowed_cycles=None,
        duration_charges=1,
    )
    svc, _, _ = _service(_sub(), coupon=coupon)
    out = svc.validate_coupon("TESTE", BillingCycle.MONTHLY)
    assert out.is_valid is True
    assert out.duration_charges == 1
