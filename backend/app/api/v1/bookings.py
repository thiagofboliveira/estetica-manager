from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import BookingSvc
from app.domain.bookings.state_machine import InvalidBookingTransitionError
from app.schemas.booking import BookingCreate, BookingOut, BookingUpdate
from app.services.booking_service import BookingNotFoundError

router = APIRouter(prefix="/bookings", tags=["bookings"])


def _to_out(booking) -> BookingOut:
    """BookingOut com os nomes preenchidos: o modelo só tem as relações (patient/procedure),
    então model_validate sozinho devolvia patient_name e procedure_name vazios e o card do
    Início mostrava "Procedimento" no lugar do serviço."""
    out = BookingOut.model_validate(booking)
    out.patient_name = booking.patient.name if booking.patient else None
    out.procedure_name = booking.procedure.name if booking.procedure else None
    return out


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: BookingCreate,
    svc: BookingSvc,
    response: Response,
) -> BookingOut:
    """Cria um agendamento provisório / reserva de horário (TASK-034b, MVP v7.1 §16.6)."""
    booking, warnings = svc.create(payload)
    if warnings:
        response.headers["X-Warnings"] = "; ".join(warnings)
    return _to_out(booking)


@router.get("", response_model=list[BookingOut])
def list_bookings(
    svc: BookingSvc,
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
) -> list[BookingOut]:
    """Lista agendamentos provisórios em intervalo de datas (TASK-034b)."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "A data final deve ser maior ou igual à data inicial",
        )
    bookings = svc.list_bookings(date_from, date_to)
    return [_to_out(b) for b in bookings]


@router.get("/pending", response_model=list[BookingOut])
def list_pending_bookings(svc: BookingSvc) -> list[BookingOut]:
    """Agendamentos futuros ainda não confirmados (inbox da página inicial)."""
    return [_to_out(b) for b in svc.list_pending()]


@router.patch("/{booking_id}", response_model=BookingOut)
def update_booking(
    booking_id: UUID,
    payload: BookingUpdate,
    svc: BookingSvc,
    response: Response,
) -> BookingOut:
    """Atualiza ou cancela um agendamento provisório (TASK-034b)."""
    try:
        booking, warnings = svc.update(booking_id, payload)
        if warnings:
            response.headers["X-Warnings"] = "; ".join(warnings)
        return _to_out(booking)
    except BookingNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Agendamento provisório não encontrado"
        ) from exc
    except InvalidBookingTransitionError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.post("/{booking_id}/confirm", response_model=BookingOut)
def confirm_booking(booking_id: UUID, svc: BookingSvc) -> BookingOut:
    """Registra a confirmação de presença do agendamento público (anti-no-show)."""
    try:
        booking = svc.confirm(booking_id)
        return _to_out(booking)
    except BookingNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Agendamento não encontrado"
        ) from exc
