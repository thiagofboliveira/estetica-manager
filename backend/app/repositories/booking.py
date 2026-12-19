from datetime import datetime
from uuid import UUID

from app.domain.bookings.enums import BookingStatus
from app.models.booking import Booking
from app.repositories.base import TenantRepository


class BookingRepository(TenantRepository[Booking]):
    model = Booking

    def get_by_id(self, booking_id: UUID) -> Booking | None:
        stmt = self._scoped().where(Booking.id == booking_id)
        return self._session.scalar(stmt)

    def get_by_id_and_token(self, booking_id: UUID, token: str) -> Booking | None:
        stmt = self._scoped().where(
            Booking.id == booking_id,
            Booking.management_token == token,
        )
        return self._session.scalar(stmt)

    def list_in_range(
        self,
        start_dt: datetime,
        end_dt: datetime | None,
        status: BookingStatus | None = None,
    ) -> list[Booking]:
        """`end_dt=None` = sem limite final (agenda "Todos os próximos")."""
        stmt = self._scoped().where(Booking.scheduled_at >= start_dt)
        if end_dt is not None:
            stmt = stmt.where(Booking.scheduled_at <= end_dt)
        if status:
            stmt = stmt.where(Booking.status == status)
        stmt = stmt.order_by(Booking.scheduled_at.asc())
        return list(self._session.scalars(stmt))

    def list_pending_confirmation(self, now: datetime) -> list[Booking]:
        """Agendamentos futuros ainda não confirmados, os mais recentes primeiro."""
        stmt = (
            self._scoped()
            .where(
                Booking.status == BookingStatus.SCHEDULED,
                Booking.confirmed_at.is_(None),
                Booking.scheduled_at >= now,
            )
            .order_by(Booking.created_at.desc())
        )
        return list(self._session.scalars(stmt))

    def find_conflicts(
        self, scheduled_at: datetime, exclude_booking_id: UUID | None = None
    ) -> list[Booking]:
        stmt = self._scoped().where(
            Booking.scheduled_at == scheduled_at,
            Booking.status == BookingStatus.SCHEDULED,
        )
        if exclude_booking_id:
            stmt = stmt.where(Booking.id != exclude_booking_id)
        return list(self._session.scalars(stmt))

    def list_open_for_patient(self, patient_id: UUID, limit: int) -> list[Booking]:
        """Reservas da paciente ainda não convertidas em venda
        (SCHEDULED e sem sale_id), mais recentes primeiro."""
        stmt = (
            self._scoped()
            .where(
                Booking.patient_id == patient_id,
                Booking.status == BookingStatus.SCHEDULED,
                Booking.sale_id.is_(None),
            )
            .order_by(Booking.scheduled_at.desc(), Booking.id.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt))

    def list_all_for_patient(self, patient_id: UUID) -> list[Booking]:
        """Todas as reservas da paciente, em qualquer status, mais recentes
        primeiro (LGPD: anonimizar e exportar)."""
        stmt = (
            self._scoped()
            .where(Booking.patient_id == patient_id)
            .order_by(Booking.scheduled_at.desc(), Booking.id.desc())
        )
        return list(self._session.scalars(stmt))
