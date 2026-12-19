"""Orquestra as métricas do painel Super Admin (RS-01). Regras vivem em domain/billing/saas_metrics."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from app.db.session import tenant_session
from app.domain.billing import saas_metrics as dm
from app.domain.billing.pricing import TRIAL_DAYS_DEFAULT
from app.domain.billing.subscription_state import (
    SubscriptionState,
    resolve_subscription_state,
)
from app.repositories.saas_metrics_repository import (
    ClinicSubscriptionRow,
    PlatformMetricsRepository,
    TenantActivityRepository,
)
from app.schemas.saas_metrics import (
    ClinicMetricsOut,
    SaasMetricsOut,
    SaasMetricsTotalsOut,
)


def state_of(row: ClinicSubscriptionRow, now: datetime) -> SubscriptionState:
    """Estado da assinatura pela regra única (a mesma do painel da clínica e do paywall).

    Clínica sem linha em `subscriptions`: o primeiro acesso cria um teste que
    começa no cadastro da clínica (`BillingService.get_or_create_subscription`),
    então ela é tratada como esse teste, e não como "sem assinatura"."""
    status = row.sub_status
    trial_ends_at = row.trial_ends_at
    if status is None and row.clinic_created_at is not None:
        created = row.clinic_created_at
        if created.tzinfo is None:  # banco sem fuso (SQLite nos testes): a coluna é UTC
            created = created.replace(tzinfo=UTC)
        status = "TRIALING"
        trial_ends_at = created + timedelta(days=TRIAL_DAYS_DEFAULT)
    return resolve_subscription_state(
        free_pass=row.free_pass,
        status=status,
        trial_ends_at=trial_ends_at,
        current_period_end=row.current_period_end,
        now=now,
    )


class SaasMetricsService:
    def __init__(self, repo: PlatformMetricsRepository) -> None:
        self._repo = repo

    def states_by_clinic(self, now: datetime) -> dict[UUID, SubscriptionState]:
        """Estado da assinatura de cada clínica, para a tela de Clínicas."""
        return {row.clinic_id: state_of(row, now) for row in self._repo.list_clinic_subscriptions()}

    def compute(self, now: datetime) -> SaasMetricsOut:
        since = now - timedelta(days=dm.ACTIVITY_WINDOW_DAYS)
        pros = self._repo.professional_ids_by_clinic()
        clinics: list[ClinicMetricsOut] = []

        for row in self._repo.list_clinic_subscriptions():
            appointments = sales = 0
            last_activity: datetime | None = None
            # Uma sessão por profissional: sales/sessions têm RLS estrito.
            for pid in pros.get(row.clinic_id, []):
                with tenant_session(pid) as s:
                    a = TenantActivityRepository(s).activity(since)
                appointments += a.appointments
                sales += a.sales
                last_activity = dm.latest(last_activity, a.last_activity_at)

            state = state_of(row, now)
            status = state.code
            clinics.append(
                ClinicMetricsOut(
                    clinic_id=row.clinic_id,
                    name=row.name,
                    is_active=row.is_active,
                    subscription_status=status,
                    has_access=state.has_access,
                    trial_days_left=dm.trial_days_left(status, row.trial_ends_at, now),
                    mrr=str(
                        dm.clinic_mrr(
                            display_status=status,
                            clinic_active=row.is_active,
                            amount=row.sub_amount,
                            cycle=row.sub_cycle,
                        )
                    ),
                    appointments_30d=appointments,
                    sales_30d=sales,
                    last_activity_at=last_activity,
                    risk_reasons=dm.churn_risk_reasons(
                        display_status=status,
                        clinic_active=row.is_active,
                        last_activity_at=last_activity,
                        now=now,
                    ),
                    signup_origin=dm.signup_origin(row.signup_attribution),
                )
            )

        totals = SaasMetricsTotalsOut(
            mrr=str(sum((Decimal(c.mrr) for c in clinics), Decimal("0.00"))),
            clinics_total=len(clinics),
            status_counts=dict(Counter(c.subscription_status for c in clinics)),
            at_risk_count=sum(1 for c in clinics if c.risk_reasons),
            appointments_30d=sum(c.appointments_30d for c in clinics),
            sales_30d=sum(c.sales_30d for c in clinics),
        )
        return SaasMetricsOut(generated_at=now, totals=totals, clinics=clinics)
