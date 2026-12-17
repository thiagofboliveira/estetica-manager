"""Ajuda os testes a colocar uma clínica num plano da tela de Planos."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.subscription import Subscription, SubscriptionStatus


def put_clinic_on_plan(session: Session, clinic_id: UUID, plan_id: str) -> None:
    """Cria a assinatura da clínica já no plano pedido (trial ativo)."""
    now = datetime.now(UTC)
    session.add(
        Subscription(
            clinic_id=clinic_id,
            plan_id=plan_id,
            status=SubscriptionStatus.TRIALING,
            trial_started_at=now,
            trial_ends_at=now + timedelta(days=14),
        )
    )
    session.flush()
