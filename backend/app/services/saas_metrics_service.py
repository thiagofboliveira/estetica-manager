"""Orquestra as métricas do painel Super Admin (RS-01). Regras vivem em domain/billing/saas_metrics."""

from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal

from app.db.session import tenant_session
from app.domain.billing import saas_metrics as dm
from app.repositories.saas_metrics_repository import (
    PlatformMetricsRepository,
    TenantActivityRepository,
)
from app.schemas.saas_metrics import (
    ClinicMetricsOut,
    SaasMetricsOut,
    SaasMetricsTotalsOut,
)


class SaasMetricsService:
    def __init__(self, repo: PlatformMetricsRepository) -> None:
        self._repo = repo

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

            status = dm.classify_subscription(
                free_pass=row.free_pass,
                status=row.sub_status,
                trial_ends_at=row.trial_ends_at,
                now=now,
            )
            clinics.append(
                ClinicMetricsOut(
                    clinic_id=row.clinic_id,
                    name=row.name,
                    is_active=row.is_active,
                    subscription_status=status,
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
