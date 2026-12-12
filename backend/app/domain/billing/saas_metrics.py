"""Métricas do negócio SaaS (painel Super Admin): MRR, status e risco de cancelamento.

Puro: sem SQLAlchemy, sem FastAPI, sem I/O.

Regras (RS-01):
- MRR soma só assinaturas ATIVAS de clínicas ativas, normalizadas para mês
  (mensal = valor, trimestral = valor/3, anual = valor/12). Passe livre NÃO é receita.
- "Última atividade" é derivada da venda/agendamento mais recente — não é
  "último acesso" (não medimos login).
- Risco de cancelamento é um sinal simples, não uma previsão.
"""

from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.domain.billing.pricing import BillingCycle

CENT = Decimal("0.01")
INACTIVITY_RISK_DAYS = 14
ACTIVITY_WINDOW_DAYS = 30

_CYCLE_MONTHS = {
    BillingCycle.MONTHLY: 1,
    BillingCycle.QUARTERLY: 3,
    BillingCycle.YEARLY: 12,
}

# Status exibido da assinatura (ver classify_subscription).
FREE_PASS = "FREE_PASS"
TRIAL = "TRIAL"
TRIAL_EXPIRED = "TRIAL_EXPIRED"
ACTIVE = "ACTIVE"
PAST_DUE = "PAST_DUE"
CANCELED = "CANCELED"
EXPIRED = "EXPIRED"
NONE = "NONE"

RISK_PAST_DUE = "PAST_DUE"
RISK_NO_RECENT_ACTIVITY = "NO_RECENT_ACTIVITY"


def monthly_amount(amount: Decimal, cycle: BillingCycle | str) -> Decimal:
    """Valor da cobrança do ciclo normalizado para um mês (2 casas, ROUND_HALF_UP)."""
    months = _CYCLE_MONTHS[BillingCycle(cycle)]
    return (amount / Decimal(months)).quantize(CENT, rounding=ROUND_HALF_UP)


def classify_subscription(
    *,
    free_pass: bool,
    status: str | None,
    trial_ends_at: datetime | None,
    now: datetime,
) -> str:
    """Status exibido: passe livre vence qualquer coisa; teste vencido é separado."""
    if free_pass:
        return FREE_PASS
    if status is None:
        return NONE
    if status == "TRIALING":
        if trial_ends_at is not None and now <= trial_ends_at:
            return TRIAL
        return TRIAL_EXPIRED
    if status in (ACTIVE, PAST_DUE, CANCELED, EXPIRED):
        return status
    return NONE


def trial_days_left(display_status: str, trial_ends_at: datetime | None, now: datetime) -> int | None:
    """Dias inteiros restantes de teste; None quando não está em teste."""
    if display_status != TRIAL or trial_ends_at is None:
        return None
    return max(0, (trial_ends_at - now).days)


def clinic_mrr(
    *,
    display_status: str,
    clinic_active: bool,
    amount: Decimal | None,
    cycle: BillingCycle | str | None,
) -> Decimal:
    """MRR da clínica: só assinatura ACTIVE de clínica ativa conta."""
    if display_status != ACTIVE or not clinic_active or amount is None or cycle is None:
        return Decimal("0.00")
    return monthly_amount(amount, cycle)


def churn_risk_reasons(
    *,
    display_status: str,
    clinic_active: bool,
    last_activity_at: datetime | None,
    now: datetime,
) -> list[str]:
    """Sinais de risco: inadimplente, ou ativa sem venda/agendamento há 14 dias."""
    if not clinic_active:
        return []
    reasons: list[str] = []
    if display_status == PAST_DUE:
        reasons.append(RISK_PAST_DUE)
    if display_status == ACTIVE and (
        last_activity_at is None or last_activity_at < now - timedelta(days=INACTIVITY_RISK_DAYS)
    ):
        reasons.append(RISK_NO_RECENT_ACTIVITY)
    return reasons


def latest(*moments: datetime | None) -> datetime | None:
    present = [m for m in moments if m is not None]
    return max(present) if present else None
