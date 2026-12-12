"""RS-01: regras puras de MRR, status e risco (sem banco)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.billing import saas_metrics as m
from app.domain.billing.pricing import BillingCycle

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("amount", "cycle", "expected"),
    [
        ("80.00", BillingCycle.MONTHLY, "80.00"),
        ("195.00", BillingCycle.QUARTERLY, "65.00"),
        ("600.00", BillingCycle.YEARLY, "50.00"),
        ("100.00", BillingCycle.QUARTERLY, "33.33"),
        ("100.00", "YEARLY", "8.33"),
    ],
)
def test_monthly_amount_normaliza_para_mes(amount, cycle, expected):
    assert m.monthly_amount(Decimal(amount), cycle) == Decimal(expected)


def test_so_assinatura_ativa_de_clinica_ativa_conta_no_mrr():
    kw = {"amount": Decimal("80.00"), "cycle": BillingCycle.MONTHLY}
    assert m.clinic_mrr(display_status=m.ACTIVE, clinic_active=True, **kw) == Decimal("80.00")
    for status in (m.FREE_PASS, m.TRIAL, m.TRIAL_EXPIRED, m.PAST_DUE, m.CANCELED, m.EXPIRED, m.NONE):
        assert m.clinic_mrr(display_status=status, clinic_active=True, **kw) == Decimal("0.00")
    assert m.clinic_mrr(display_status=m.ACTIVE, clinic_active=False, **kw) == Decimal("0.00")


def test_passe_livre_vence_qualquer_status_e_nao_e_receita():
    s = m.classify_subscription(free_pass=True, status="ACTIVE", trial_ends_at=None, now=NOW)
    assert s == m.FREE_PASS


def test_classifica_teste_vigente_e_vencido():
    ends = NOW + timedelta(days=5, hours=3)
    assert m.classify_subscription(free_pass=False, status="TRIALING", trial_ends_at=ends, now=NOW) == m.TRIAL
    past = NOW - timedelta(days=1)
    assert (
        m.classify_subscription(free_pass=False, status="TRIALING", trial_ends_at=past, now=NOW)
        == m.TRIAL_EXPIRED
    )
    assert m.classify_subscription(free_pass=False, status=None, trial_ends_at=None, now=NOW) == m.NONE
    assert m.trial_days_left(m.TRIAL, ends, NOW) == 5
    assert m.trial_days_left(m.ACTIVE, ends, NOW) is None


def test_risco_inadimplente_e_ativa_sem_atividade():
    recent = NOW - timedelta(days=3)
    old = NOW - timedelta(days=15)
    kw = {"clinic_active": True, "now": NOW}
    assert m.churn_risk_reasons(display_status=m.PAST_DUE, last_activity_at=recent, **kw) == [m.RISK_PAST_DUE]
    assert m.churn_risk_reasons(display_status=m.ACTIVE, last_activity_at=old, **kw) == [
        m.RISK_NO_RECENT_ACTIVITY
    ]
    assert m.churn_risk_reasons(display_status=m.ACTIVE, last_activity_at=None, **kw) == [
        m.RISK_NO_RECENT_ACTIVITY
    ]
    assert m.churn_risk_reasons(display_status=m.ACTIVE, last_activity_at=recent, **kw) == []
    # Em teste, passe livre e clínica inativa não entram no sinal de inatividade.
    assert m.churn_risk_reasons(display_status=m.TRIAL, last_activity_at=None, **kw) == []
    assert m.churn_risk_reasons(display_status=m.FREE_PASS, last_activity_at=None, **kw) == []
    assert (
        m.churn_risk_reasons(display_status=m.PAST_DUE, last_activity_at=None, clinic_active=False, now=NOW)
        == []
    )
