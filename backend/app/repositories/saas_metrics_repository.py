"""Leituras de plataforma para o painel Super Admin (RS-01 e RS-02).

Duas sessões, de propósito:
- `PlatformMetricsRepository` usa a sessão de plataforma (clinics, subscriptions,
  professionals são visíveis com bypass_tenant).
- `TenantActivityRepository` usa a sessão de UM profissional (sales/sessions/bookings
  têm RLS estrito): só devolve contagens e datas, nunca dado de paciente.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.domain.bookings.enums import BookingStatus
from app.models.booking import Booking
from app.models.clinic import Clinic
from app.models.impersonation_action import ImpersonationAction
from app.models.professional import Professional
from app.models.sale import Sale, SaleStatus
from app.models.session import Session as SessionModel
from app.models.session import SessionStatus
from app.models.subscription import Subscription
from app.models.user import User


@dataclass(frozen=True)
class ImpersonationActionRow:
    action: ImpersonationAction
    actor_name: str | None
    target_name: str | None


@dataclass(frozen=True)
class ClinicSubscriptionRow:
    clinic_id: UUID
    name: str
    is_active: bool
    free_pass: bool
    sub_status: str | None
    sub_amount: Decimal | None
    sub_cycle: str | None
    trial_ends_at: datetime | None
    current_period_end: datetime | None = None
    clinic_created_at: datetime | None = None
    signup_attribution: dict | None = None


@dataclass(frozen=True)
class ActivityCounts:
    appointments: int
    sales: int
    last_activity_at: datetime | None


class PlatformMetricsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_clinic_subscriptions(self) -> list[ClinicSubscriptionRow]:
        stmt = (
            select(
                Clinic.id,
                Clinic.name,
                Clinic.is_active,
                Clinic.free_pass,
                Subscription.status,
                Subscription.amount,
                Subscription.cycle,
                Subscription.trial_ends_at,
                Subscription.current_period_end,
                Clinic.created_at,
                Clinic.signup_attribution,
            )
            .outerjoin(Subscription, Subscription.clinic_id == Clinic.id)
            .order_by(Clinic.created_at.asc())
        )
        rows = []
        for r in self._session.execute(stmt).all():
            status = r[4]
            cycle = r[6]
            rows.append(
                ClinicSubscriptionRow(
                    clinic_id=r[0],
                    name=r[1],
                    is_active=r[2],
                    free_pass=r[3],
                    sub_status=getattr(status, "value", status),
                    sub_amount=r[5],
                    sub_cycle=getattr(cycle, "value", cycle),
                    trial_ends_at=r[7],
                    current_period_end=r[8],
                    clinic_created_at=r[9],
                    signup_attribution=r[10],
                )
            )
        return rows

    def professional_ids_by_clinic(self) -> dict[UUID, list[UUID]]:
        stmt = select(Professional.clinic_id, Professional.id).where(
            Professional.clinic_id.is_not(None)
        )
        out: dict[UUID, list[UUID]] = {}
        for clinic_id, pid in self._session.execute(stmt).all():
            out.setdefault(clinic_id, []).append(pid)
        return out

    def list_impersonation_actions(
        self, *, limit: int, offset: int
    ) -> list[ImpersonationActionRow]:
        """Ações mais recentes primeiro, com o nome de quem fez e de quem foi a conta.

        Outer join: um usuário apagado não some do log, só fica sem nome.
        """
        actor = aliased(User)
        target = aliased(User)
        stmt = (
            select(ImpersonationAction, actor.name, target.name)
            .outerjoin(actor, actor.id == ImpersonationAction.actor_id)
            .outerjoin(target, target.id == ImpersonationAction.target_id)
            .order_by(ImpersonationAction.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return [
            ImpersonationActionRow(action=a, actor_name=an, target_name=tn)
            for a, an, tn in self._session.execute(stmt).all()
        ]

    def add_impersonation_action(
        self, *, actor_id: UUID, target_id: UUID, method: str, path: str, status_code: int
    ) -> None:
        self._session.add(
            ImpersonationAction(
                actor_id=actor_id,
                target_id=target_id,
                method=method,
                path=path,
                status_code=status_code,
            )
        )
        self._session.flush()


class TenantActivityRepository:
    """Contagens de atividade de UM profissional (sessão com tenant fixado)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def activity(self, since: datetime) -> ActivityCounts:
        sale_ok = Sale.status != SaleStatus.CANCELLED
        sess_ok = (SessionModel.scheduled_at.is_not(None)) & (
            SessionModel.status != SessionStatus.CANCELLED
        )
        # Reserva já convertida virou sessão (contada acima); cancelada não é atividade.
        book_ok = Booking.status == BookingStatus.SCHEDULED

        def count(model, cond) -> int:
            return (
                self._session.scalar(
                    select(func.count(model.id)).where(cond, model.created_at >= since)
                )
                or 0
            )

        def last(model, cond) -> datetime | None:
            return self._session.scalar(select(func.max(model.created_at)).where(cond))

        moments = [last(Sale, sale_ok), last(SessionModel, sess_ok), last(Booking, book_ok)]
        present = [m for m in moments if m is not None]
        return ActivityCounts(
            appointments=count(SessionModel, sess_ok) + count(Booking, book_ok),
            sales=count(Sale, sale_ok),
            last_activity_at=max(present) if present else None,
        )
