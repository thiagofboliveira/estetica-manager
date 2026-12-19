"""Fonte única do estado da assinatura de uma clínica.

Puro: sem SQLAlchemy, sem FastAPI, sem I/O.

Antes, cada tela tinha a sua regra: o painel da clínica e o paywall
(`BillingService.get_status`) consideravam tolerância de inadimplência e
período pago de quem cancelou; as Métricas do Super Admin não; a tela de
Clínicas mostrava `clinics.plan`, um texto livre que nada tem a ver com a
cobrança. Todas agora passam por `resolve_subscription_state`.

Códigos exibidos (a UI traduz):
- FREE_PASS: passe livre do Super Admin; vence qualquer status gravado.
- TRIAL / TRIAL_EXPIRED: teste vigente / vencido sem pagamento. O status
  gravado `EXPIRED` só é escrito quando o teste vence sem pagamento, por isso
  aparece como TRIAL_EXPIRED.
- ACTIVE: paga. Único estado que conta no MRR.
- PAST_DUE: inadimplente; tem acesso só na tolerância de PAST_DUE_GRACE_DAYS.
- CANCELED: cancelou; tem acesso até o fim do período já pago.
- NONE: a clínica ainda não tem assinatura registrada.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

PAST_DUE_GRACE_DAYS = 2

FREE_PASS = "FREE_PASS"
TRIAL = "TRIAL"
TRIAL_EXPIRED = "TRIAL_EXPIRED"
ACTIVE = "ACTIVE"
PAST_DUE = "PAST_DUE"
CANCELED = "CANCELED"
NONE = "NONE"


@dataclass(frozen=True)
class SubscriptionState:
    code: str
    has_access: bool
    is_trial_active: bool
    # Só em PAST_DUE: até quando o acesso segue valendo (fim da tolerância).
    grace_ends_at: datetime | None = None


def resolve_subscription_state(
    *,
    free_pass: bool,
    status: str | None,
    trial_ends_at: datetime | None,
    current_period_end: datetime | None,
    now: datetime,
) -> SubscriptionState:
    """Estado exibido e se a clínica tem acesso (o paywall usa `has_access`)."""
    if free_pass:
        return SubscriptionState(FREE_PASS, has_access=True, is_trial_active=False)

    if status == "TRIALING":
        if trial_ends_at is not None and now <= trial_ends_at:
            return SubscriptionState(TRIAL, has_access=True, is_trial_active=True)
        return SubscriptionState(TRIAL_EXPIRED, has_access=False, is_trial_active=False)

    if status == "EXPIRED":
        return SubscriptionState(TRIAL_EXPIRED, has_access=False, is_trial_active=False)

    if status == "ACTIVE":
        return SubscriptionState(ACTIVE, has_access=True, is_trial_active=False)

    if status == "CANCELED":
        paid_left = current_period_end is not None and now <= current_period_end
        return SubscriptionState(CANCELED, has_access=paid_left, is_trial_active=False)

    if status == "PAST_DUE":
        base = current_period_end or trial_ends_at
        grace_ends_at = base + timedelta(days=PAST_DUE_GRACE_DAYS) if base is not None else None
        in_grace = grace_ends_at is not None and now <= grace_ends_at
        return SubscriptionState(
            PAST_DUE, has_access=in_grace, is_trial_active=False, grace_ends_at=grace_ends_at
        )

    return SubscriptionState(NONE, has_access=False, is_trial_active=False)
