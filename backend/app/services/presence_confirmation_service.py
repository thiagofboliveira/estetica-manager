"""Confirmação de presença pela própria paciente, via link assinado (PV-01).

Sempre recebe repositórios já presos ao tenant do link (o token assinado diz
qual é); nunca procura fora dele. Uma sessão de outro tenant simplesmente não
é encontrada, e isso vira 404 na rota.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.domain.bookings.enums import BookingStatus
from app.domain.sales.session_state_machine import SessionStatus
from app.repositories.booking import BookingRepository
from app.repositories.patient import PatientRepository
from app.repositories.procedure import ProcedureRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.sale import SaleRepository
from app.repositories.sale_item import SaleItemRepository
from app.repositories.session import SessionRepository

PATIENT = "PATIENT"


class ConfirmationNotFoundError(Exception):
    pass


class ConfirmationUnavailableError(Exception):
    """Atendimento já aconteceu, foi cancelado ou concluído: não há o que confirmar."""


@dataclass(frozen=True)
class PresenceView:
    professional_name: str
    professional_phone: str | None
    timezone: str
    patient_first_name: str
    procedure_name: str
    scheduled_at: datetime | None
    state: str  # PENDING | CONFIRMED | UNAVAILABLE
    booking_id: UUID | None
    booking_token: str | None


def _first_name(name: str | None) -> str:
    return name.strip().split()[0] if name and name.strip() else ""


class PresenceConfirmationService:
    def __init__(
        self,
        professional_id: UUID,
        sessions: SessionRepository,
        bookings: BookingRepository,
        sale_items: SaleItemRepository,
        sales: SaleRepository,
        patients: PatientRepository,
        procedures: ProcedureRepository,
        professionals: ProfessionalRepository,
    ) -> None:
        self._prof_id = professional_id
        self._sessions = sessions
        self._bookings = bookings
        self._sale_items = sale_items
        self._sales = sales
        self._patients = patients
        self._procedures = procedures
        self._professionals = professionals

    def _state(self, is_scheduled: bool, scheduled_at: datetime | None, confirmed_at) -> str:
        if not is_scheduled or scheduled_at is None or scheduled_at <= datetime.now(UTC):
            return "UNAVAILABLE"
        return "CONFIRMED" if confirmed_at else "PENDING"

    def view(self, kind: str, entity_id: UUID) -> PresenceView:
        prof = self._professionals.get_by_id(self._prof_id)
        if prof is None:
            raise ConfirmationNotFoundError()
        base = {
            "professional_name": prof.name,
            "professional_phone": prof.phone,
            "timezone": prof.timezone,
        }
        if kind == "S":
            s = self._sessions.get(entity_id)
            if s is None:
                raise ConfirmationNotFoundError()
            item = self._sale_items.get(s.sale_item_id)
            sale = self._sales.get(item.sale_id) if item else None
            patient = self._patients.get(sale.patient_id) if sale else None
            proc = self._procedures.get(item.procedure_id) if item else None
            return PresenceView(
                **base,
                patient_first_name=_first_name(patient.name if patient else None),
                procedure_name=proc.name if proc else "Atendimento",
                scheduled_at=s.scheduled_at,
                state=self._state(s.status == SessionStatus.SCHEDULED, s.scheduled_at, s.confirmed_at),
                booking_id=None,
                booking_token=None,
            )
        b = self._bookings.get(entity_id)
        if b is None:
            raise ConfirmationNotFoundError()
        name = b.patient.name if b.patient else b.patient_name_hint
        return PresenceView(
            **base,
            patient_first_name=_first_name(name),
            procedure_name=b.procedure.name if b.procedure else "Atendimento",
            scheduled_at=b.scheduled_at,
            state=self._state(b.status == BookingStatus.SCHEDULED, b.scheduled_at, b.confirmed_at),
            booking_id=b.id,
            booking_token=b.management_token,
        )

    def confirm(self, kind: str, entity_id: UUID) -> PresenceView:
        """Idempotente: confirmar duas vezes não muda o primeiro registro."""
        current = self.view(kind, entity_id)
        if current.state == "UNAVAILABLE":
            raise ConfirmationUnavailableError()
        if current.state == "PENDING":
            entity = self._sessions.get(entity_id) if kind == "S" else self._bookings.get(entity_id)
            if entity is None:
                raise ConfirmationNotFoundError()
            entity.confirmed_at = datetime.now(UTC)
            entity.confirmed_via = PATIENT
            (self._sessions if kind == "S" else self._bookings).flush()
        return self.view(kind, entity_id)
