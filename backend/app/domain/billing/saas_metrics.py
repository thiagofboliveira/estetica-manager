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

# Status exibido: a regra mora em subscription_state (fonte única para todas as telas).
from app.domain.billing.subscription_state import ACTIVE as ACTIVE
from app.domain.billing.subscription_state import CANCELED as CANCELED
from app.domain.billing.subscription_state import FREE_PASS as FREE_PASS
from app.domain.billing.subscription_state import NONE as NONE
from app.domain.billing.subscription_state import PAST_DUE as PAST_DUE
from app.domain.billing.subscription_state import TRIAL as TRIAL
from app.domain.billing.subscription_state import TRIAL_EXPIRED as TRIAL_EXPIRED

CENT = Decimal("0.01")
INACTIVITY_RISK_DAYS = 14
ACTIVITY_WINDOW_DAYS = 30

_CYCLE_MONTHS = {
    BillingCycle.MONTHLY: 1,
    BillingCycle.QUARTERLY: 3,
    BillingCycle.YEARLY: 12,
}

RISK_PAST_DUE = "PAST_DUE"
RISK_NO_RECENT_ACTIVITY = "NO_RECENT_ACTIVITY"


def monthly_amount(amount: Decimal, cycle: BillingCycle | str) -> Decimal:
    """Valor da cobrança do ciclo normalizado para um mês (2 casas, ROUND_HALF_UP)."""
    months = _CYCLE_MONTHS[BillingCycle(cycle)]
    return (amount / Decimal(months)).quantize(CENT, rounding=ROUND_HALF_UP)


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


def signup_origin(attribution: dict | None) -> str | None:
    """Rótulo curto de onde veio o cadastro, para a tela de métricas.

    utm_source (+ campanha) tem prioridade; sem UTM, o domínio de origem;
    cadastro registrado sem nenhum dos dois é "direto". None = clínica sem
    registro de origem (anterior à medição ou criada pelo super-admin).
    """
    if attribution is None:
        return None
    source = (attribution.get("utm_source") or "").strip()
    if source:
        campaign = (attribution.get("utm_campaign") or "").strip()
        return f"{source} / {campaign}" if campaign else source
    referrer = (attribution.get("referrer") or "").strip()
    return referrer or "direto"
