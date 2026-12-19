"""Fonte única do estado da assinatura (sem banco).

O painel da clínica, o paywall, as Métricas e a tela de Clínicas do Super
Admin usam todos `resolve_subscription_state`. Estes testes fixam a regra."""

from datetime import UTC, datetime, timedelta

import pytest

from app.domain.billing import subscription_state as st

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
FUTURE = NOW + timedelta(days=5)
PAST = NOW - timedelta(days=10)


def _state(*, free_pass=False, status=None, trial_ends_at=None, current_period_end=None):
    return st.resolve_subscription_state(
        free_pass=free_pass,
        status=status,
        trial_ends_at=trial_ends_at,
        current_period_end=current_period_end,
        now=NOW,
    )


@pytest.mark.parametrize("status", [None, "TRIALING", "EXPIRED", "ACTIVE", "PAST_DUE", "CANCELED"])
def test_passe_livre_sempre_tem_acesso(status):
    s = _state(free_pass=True, status=status, trial_ends_at=PAST)
    assert s.code == st.FREE_PASS
    assert s.has_access is True


def test_teste_vigente_e_vencido():
    vigente = _state(status="TRIALING", trial_ends_at=FUTURE)
    assert (vigente.code, vigente.has_access, vigente.is_trial_active) == (st.TRIAL, True, True)
    vencido = _state(status="TRIALING", trial_ends_at=PAST)
    assert (vencido.code, vencido.has_access, vencido.is_trial_active) == (
        st.TRIAL_EXPIRED,
        False,
        False,
    )


def test_expired_gravado_e_teste_vencido():
    # `EXPIRED` só é gravado quando o teste vence sem pagamento: mesma coisa
    # que TRIALING vencido. Antes, as Métricas mostravam "Expirada" e o painel
    # da clínica "degustação encerrada" para o mesmo dado.
    s = _state(status="EXPIRED", trial_ends_at=PAST)
    assert s.code == st.TRIAL_EXPIRED
    assert s.has_access is False


def test_ativa_tem_acesso():
    s = _state(status="ACTIVE", trial_ends_at=PAST, current_period_end=FUTURE)
    assert (s.code, s.has_access) == (st.ACTIVE, True)


def test_cancelada_tem_acesso_ate_o_fim_do_periodo_pago():
    assert _state(status="CANCELED", current_period_end=FUTURE).has_access is True
    assert _state(status="CANCELED", current_period_end=PAST).has_access is False
    assert _state(status="CANCELED", current_period_end=None).has_access is False
    assert _state(status="CANCELED", current_period_end=FUTURE).code == st.CANCELED


def test_inadimplente_tem_tolerancia_de_dois_dias():
    ontem = NOW - timedelta(days=1)
    tres_dias = NOW - timedelta(days=3)
    assert _state(status="PAST_DUE", current_period_end=ontem).has_access is True
    assert _state(status="PAST_DUE", current_period_end=tres_dias).has_access is False
    # Sem período pago, a base é o fim do teste.
    assert _state(status="PAST_DUE", trial_ends_at=ontem).has_access is True
    assert _state(status="PAST_DUE", current_period_end=ontem).code == st.PAST_DUE


def test_inadimplente_informa_ate_quando_o_acesso_vale():
    ontem = NOW - timedelta(days=1)
    assert _state(status="PAST_DUE", current_period_end=ontem).grace_ends_at == ontem + timedelta(days=2)
    # Sem período pago, a base é o fim do teste.
    assert _state(status="PAST_DUE", trial_ends_at=ontem).grace_ends_at == ontem + timedelta(days=2)
    # Depois do prazo o acesso acaba, e o prazo continua informado.
    vencido = _state(status="PAST_DUE", current_period_end=NOW - timedelta(days=3))
    assert vencido.has_access is False and vencido.grace_ends_at is not None
    # Fora de PAST_DUE não existe prazo de tolerância.
    assert _state(status="ACTIVE").grace_ends_at is None
    assert _state(status="CANCELED", current_period_end=FUTURE).grace_ends_at is None


def test_sem_assinatura_nao_tem_acesso():
    s = _state(status=None)
    assert (s.code, s.has_access) == (st.NONE, False)
