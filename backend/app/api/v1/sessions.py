from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import (
    AgendaSvc,
    CurrentUser,
    DbSession,
    SessionSvc,
    resolve_clinic_scope,
)
from app.domain.sales.session_state_machine import InvalidSessionTransitionError
from app.schemas.session import (
    AgendaItemOut,
    FreeSlotsOut,
    OpenPackageOut,
    SessionDetailOut,
    SessionUpdate,
    UnconfirmedSessionOut,
)
from app.services.session_service import SessionNotFoundError

router = APIRouter(prefix="", tags=["sessions"])


@router.get("/free-slots", response_model=FreeSlotsOut)
def get_free_slots(
    svc: AgendaSvc,
    day: date = Query(alias="date"),
    procedure_id: UUID | None = Query(default=None),
    exclude_item_id: UUID | None = Query(
        default=None,
        description="Ao remarcar: o próprio atendimento não bloqueia o novo horário.",
    ),
) -> FreeSlotsOut:
    """Épico A — "Modo Ocupado" (roadmap 2026-09-02): horários livres do
    dia, com mensagem pronta pra colar no WhatsApp."""
    slots, message = svc.get_free_slots(
        day, exclude_item_id=exclude_item_id, procedure_id=procedure_id
    )
    return FreeSlotsOut(slots=slots, message=message)


@router.get("/sessions", response_model=list[AgendaItemOut])
def get_sessions_agenda(
    svc: SessionSvc,
    user: CurrentUser,
    session: DbSession,
    date_from: date = Query(alias="from"),
    date_to: date | None = Query(
        default=None,
        alias="to",
        description="Sem `to`: todos os atendimentos a partir de `from`.",
    ),
    scope: str = Query(default="me", description="me | clinic"),
    professional_id: UUID | None = Query(default=None),
) -> list[AgendaItemOut]:
    """Retorna a agenda do período (sessões agendadas + bookings provisórios),
    convertidas no fuso horário da profissional (TASK-032, MVP v6 §16).

    Sem `to`, devolve tudo a partir de `from` em ordem cronológica: é a visão
    padrão da agenda ("Todos os próximos")."""
    if date_to is not None and date_to < date_from:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "A data final deve ser maior ou igual à data inicial.",
        )

    target_pids, resolved_scope, _ = resolve_clinic_scope(
        user=user,
        session=session,
        scope=scope,
        target_professional_id=professional_id,
    )

    if resolved_scope == "me" and target_pids == [user.id]:
        return svc.get_agenda(date_from, date_to)

    return svc.get_aggregated_agenda(
        professional_ids=target_pids,
        from_date=date_from,
        to_date=date_to,
    )


@router.get("/sessions/awaiting-outcome", response_model=list[AgendaItemOut])
def list_awaiting_outcome(svc: SessionSvc) -> list[AgendaItemOut]:
    """Atendimentos passados ainda sem desfecho (últimos 30 dias)."""
    return svc.list_awaiting_outcome()


@router.get("/sessions/{item_id}/reschedule-message")
def get_reschedule_message(item_id: UUID, svc: SessionSvc) -> dict[str, str]:
    """Mensagem de WhatsApp avisando a remarcação (sessão ou reserva), com o link
    para a paciente confirmar o novo horário."""
    try:
        return {"message": svc.reschedule_message(item_id)}
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/sessions/unconfirmed", response_model=list[UnconfirmedSessionOut])
def list_unconfirmed_sessions(svc: SessionSvc) -> list[UnconfirmedSessionOut]:
    """Lista sessões e reservas agendadas para amanhã que ainda não foram confirmadas (EPIC-S2-02, TASK-BACK-S2-06)."""
    return svc.list_unconfirmed()


@router.post("/sessions/{session_id}/confirm", response_model=SessionDetailOut)
def confirm_session(session_id: UUID, svc: SessionSvc) -> SessionDetailOut:
    """Registra a confirmação de presença da sessão (EPIC-S2-02, TASK-BACK-S2-10)."""
    try:
        session = svc.confirm(session_id)
        return SessionDetailOut.model_validate(session)
    except SessionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sessão não encontrada") from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.get("/packages/open", response_model=list[OpenPackageOut])
def get_open_packages(svc: SessionSvc) -> list[OpenPackageOut]:
    """Lista pacotes com saldo de sessões em aberto / não agendadas (TASK-034)."""
    return svc.get_open_packages()


@router.patch("/sessions/{session_id}", response_model=SessionDetailOut)
def update_session(
    session_id: UUID,
    payload: SessionUpdate,
    svc: SessionSvc,
    response: Response,
) -> SessionDetailOut:
    """Atualiza sessão: data/hora, status, observações ou custo customizado (TASK-016, TASK-033)."""
    try:
        session, warnings = svc.update(session_id, payload)
        if warnings:
            response.headers["X-Warnings"] = "; ".join(warnings)
        return SessionDetailOut.model_validate(session)
    except SessionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sessão não encontrada") from exc
    except InvalidSessionTransitionError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
