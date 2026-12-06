"""Confirmação de presença pela paciente, sem login (PV-01).

O link chega no lembrete do WhatsApp. O token assinado (app/core/signed_links.py)
diz o tenant e o atendimento; um token inválido recebe o mesmo 404 de um
atendimento inexistente, para não revelar nada.
"""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.api.v1.public_agenda import PublicQueryRateLimit
from app.core import signed_links
from app.db.session import tenant_session
from app.repositories.booking import BookingRepository
from app.repositories.patient import PatientRepository
from app.repositories.procedure import ProcedureRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.sale import SaleRepository
from app.repositories.sale_item import SaleItemRepository
from app.repositories.session import SessionRepository
from app.schemas.base import OutputSchema
from app.services.presence_confirmation_service import (
    ConfirmationNotFoundError,
    ConfirmationUnavailableError,
    PresenceConfirmationService,
    PresenceView,
)

router = APIRouter(prefix="/public/confirmations", tags=["public-confirmation"])

_NOT_FOUND = "Link de confirmação inválido ou expirado."


class PresenceOut(OutputSchema):
    professional_name: str
    professional_phone: str | None
    timezone: str
    patient_first_name: str
    procedure_name: str
    scheduled_at: datetime | None
    state: str
    booking_id: UUID | None
    booking_token: str | None


def _target(token: str) -> signed_links.LinkTarget:
    if not signed_links.is_enabled():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Confirmação por link indisponível.")
    target = signed_links.verify(token)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, _NOT_FOUND)
    return target


def _service(session, prof_id: UUID) -> PresenceConfirmationService:
    return PresenceConfirmationService(
        professional_id=prof_id,
        sessions=SessionRepository(session, prof_id),
        bookings=BookingRepository(session, prof_id),
        sale_items=SaleItemRepository(session, prof_id),
        sales=SaleRepository(session, prof_id),
        patients=PatientRepository(session, prof_id),
        procedures=ProcedureRepository(session, prof_id),
        professionals=ProfessionalRepository(session, prof_id),
    )


def _out(view: PresenceView) -> PresenceOut:
    return PresenceOut(**view.__dict__)


@router.get("/{token}", response_model=PresenceOut)
def get_confirmation(token: str, _rate_limit: PublicQueryRateLimit = None) -> PresenceOut:
    target = _target(token)
    with tenant_session(target.professional_id) as session:
        try:
            return _out(_service(session, target.professional_id).view(target.kind, target.entity_id))
        except ConfirmationNotFoundError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, _NOT_FOUND) from exc


@router.post("/{token}", response_model=PresenceOut)
def confirm_presence(token: str, _rate_limit: PublicQueryRateLimit = None) -> PresenceOut:
    target = _target(token)
    with tenant_session(target.professional_id) as session:
        try:
            return _out(_service(session, target.professional_id).confirm(target.kind, target.entity_id))
        except ConfirmationNotFoundError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, _NOT_FOUND) from exc
        except ConfirmationUnavailableError as exc:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Este atendimento não está mais aguardando confirmação.",
            ) from exc
