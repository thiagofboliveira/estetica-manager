from datetime import datetime
from uuid import UUID

from app.schemas.base import OutputSchema


class ClinicMetricsOut(OutputSchema):
    clinic_id: UUID
    name: str
    is_active: bool
    # TRIAL | TRIAL_EXPIRED | ACTIVE | PAST_DUE | CANCELED | FREE_PASS | NONE
    # (regra única em app/domain/billing/subscription_state.py)
    subscription_status: str
    # Se a clínica passa pelo paywall hoje (mesma regra de /billing/status).
    has_access: bool
    trial_days_left: int | None
    mrr: str  # Decimal como string (I1)
    appointments_30d: int
    sales_30d: int
    # Venda/agendamento mais recente — NÃO é último acesso (login não é medido).
    last_activity_at: datetime | None
    # PAST_DUE | NO_RECENT_ACTIVITY
    risk_reasons: list[str]
    # De onde veio o cadastro ("instagram / bio", "l.instagram.com", "direto").
    # None = sem registro (clínica antiga ou criada pelo super-admin).
    signup_origin: str | None = None


class SaasMetricsTotalsOut(OutputSchema):
    mrr: str  # só assinaturas ACTIVE; passe livre não conta
    clinics_total: int
    status_counts: dict[str, int]
    at_risk_count: int
    appointments_30d: int
    sales_30d: int


class SaasMetricsOut(OutputSchema):
    generated_at: datetime
    totals: SaasMetricsTotalsOut
    clinics: list[ClinicMetricsOut]


class ImpersonationActionOut(OutputSchema):
    id: UUID
    actor_id: UUID
    actor_name: str | None = None
    target_id: UUID
    target_name: str | None = None
    method: str
    path: str
    status_code: int
    created_at: datetime
