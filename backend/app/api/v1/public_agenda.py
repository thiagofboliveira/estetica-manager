"""Public Agenda & Booking API — Links públicos para agendamento na bio e WhatsApp.

Permite que pacientes visualizem procedimentos, horários livres e criem reservas
sem necessidade de autenticação (zero atrito). Todas as operações de agendamento
geram um `management_token` seguro para consulta, remarcação e cancelamento pela paciente.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.phone import InvalidPhoneError, normalize_br_phone
from app.core.rate_limit import InMemoryRateLimiter
from app.core.tz import today_in_timezone
from app.db.session import tenant_session, unsafe_session_without_tenant
from app.domain.assistant.agent import ClinicCtx, FaqCtx, ProcedureCtx
from app.domain.assistant.privacy import mask_personal_data
from app.domain.events import EventName
from app.models.assistant import AssistantQuestion
from app.models.booking import Booking
from app.models.procedure import Procedure, ProcedureType
from app.models.professional import Professional
from app.models.user import PLATFORM_ROLE, User
from app.repositories.assistant import (
    AssistantFaqRepository,
    AssistantQuestionRepository,
    clinic_ai_usage,
)
from app.repositories.booking import BookingRepository
from app.repositories.clinic import ClinicRepository
from app.repositories.event import EventRepository
from app.repositories.financial_settings import FinancialSettingsRepository
from app.repositories.patient import PatientRepository
from app.repositories.procedure import ProcedureRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.return_opportunity import ReturnOpportunityRepository
from app.repositories.sale import SaleRepository
from app.repositories.sale_item import SaleItemRepository
from app.repositories.schedule import ScheduleBlockRepository, WorkDayRepository
from app.repositories.session import SessionRepository
from app.schemas.assistant import (
    PublicAiAnswerOut,
    PublicEventIn,
    PublicQuestionIn,
    PublicQuestionOut,
)
from app.schemas.booking import (
    BookingCreate,
    PublicBookingCreate,
    PublicBookingOut,
    PublicBookingReschedule,
    PublicFaqOut,
    PublicProcedureOut,
    PublicProfessionalInfo,
)
from app.services.agenda_service import AgendaService
from app.services.ai_providers import JsonChatProvider, build_assistant_provider
from app.services.assistant_ai_service import (
    AiOutcome,
    answer_question,
    month_start_utc,
)
from app.services.booking_service import (
    BookingConflictError,
    BookingInvalidStateError,
    BookingService,
)
from app.services.event_service import EventService
from app.services.financial_settings_service import FinancialSettingsService
from app.services.push_service import notify_new_booking, notify_new_question
from app.services.session_service import SessionService

router = APIRouter(prefix="/public", tags=["public-agenda"])

# Rate limiters por IP para proteção anti-abuso/DDoS
_booking_rate_limiter = InMemoryRateLimiter(max_calls=20, window=timedelta(hours=1))
_query_rate_limiter = InMemoryRateLimiter(max_calls=120, window=timedelta(hours=1))
# Chat da página pública (AST-S1): dúvida escrita é rara e gera push; evento é barato.
_question_rate_limiter = InMemoryRateLimiter(max_calls=10, window=timedelta(hours=1))
_assistant_event_rate_limiter = InMemoryRateLimiter(max_calls=120, window=timedelta(hours=1))
# Teto por profissional, além do por IP: o IP vem do X-Forwarded-For e pode ser
# forjado, então só o limite por IP não impede encher a caixa de dúvidas (e o
# celular dela de push) trocando o cabeçalho a cada chamada.
_question_per_professional_limiter = InMemoryRateLimiter(
    max_calls=30, window=timedelta(hours=1)
)
_assistant_event_per_professional_limiter = InMemoryRateLimiter(
    max_calls=3000, window=timedelta(hours=1)
)


def _limit_professional(limiter: InMemoryRateLimiter, prof_id: UUID, detail: str) -> None:
    retry_after = limiter.check(prof_id)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers={"Retry-After": str(max(1, int(retry_after.total_seconds())))},
        )


def check_public_booking_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    retry_after = _booking_rate_limiter.check(client_ip)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas solicitações de agendamento. Tente novamente mais tarde.",
            headers={"Retry-After": str(max(1, int(retry_after.total_seconds())))},
        )


def check_public_query_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    retry_after = _query_rate_limiter.check(client_ip)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas consultas realizadas. Aguarde um instante.",
            headers={"Retry-After": str(max(1, int(retry_after.total_seconds())))},
        )


def _limit(limiter: InMemoryRateLimiter, request: Request, detail: str) -> None:
    client_ip = request.client.host if request.client else "unknown"
    retry_after = limiter.check(client_ip)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers={"Retry-After": str(max(1, int(retry_after.total_seconds())))},
        )


def check_public_question_limit(request: Request) -> None:
    _limit(
        _question_rate_limiter,
        request,
        "Você já enviou várias dúvidas. Fale com a profissional pelo WhatsApp.",
    )


def check_assistant_event_limit(request: Request) -> None:
    _limit(_assistant_event_rate_limiter, request, "Muitas solicitações. Aguarde um instante.")


PublicBookingRateLimit = Annotated[None, Depends(check_public_booking_limit)]
PublicQueryRateLimit = Annotated[None, Depends(check_public_query_limit)]
PublicQuestionRateLimit = Annotated[None, Depends(check_public_question_limit)]
AssistantEventRateLimit = Annotated[None, Depends(check_assistant_event_limit)]


def booking_token_dep(
    x_booking_token: Annotated[str | None, Header(alias="X-Booking-Token")] = None,
    token: Annotated[str | None, Query(deprecated=True)] = None,
) -> str:
    """Token de gestão do agendamento.

    Preferir o header `X-Booking-Token`: token em query string vai para log de
    acesso, histórico e Referer. A query continua aceita só para links já
    enviados a pacientes (deprecada).
    """
    value = (x_booking_token or token or "").strip()
    if len(value) < 10:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Token do agendamento ausente ou inválido.",
        )
    return value


BookingToken = Annotated[str, Depends(booking_token_dep)]


def _resolve_slug(slug: str) -> tuple[UUID, str, str | None, str, str | None, str | None]:
    """Resolve o slug desautenticado na tabela professionals via bypass_tenant restrito."""
    clean_slug = slug.strip().lower()
    with unsafe_session_without_tenant("lookup public agenda slug") as sys_sess:
        stmt = select(
            Professional.id,
            Professional.name,
            Professional.bio,
            Professional.slug,
            Professional.avatar_url,
            Professional.specialty,
        ).join(User, User.id == Professional.user_id).where(
            Professional.slug == clean_slug,
            Professional.is_active.is_(True),
            # Conta da plataforma e login inativado não recebem agendamento.
            User.is_active.is_(True),
            User.role != PLATFORM_ROLE,
        )
        row = sys_sess.execute(stmt).first()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Agenda não encontrada para este link.",
            )
        return row[0], row[1], row[2], row[3] or clean_slug, row[4], row[5]


def _resolve_booking_tenant(booking_id: UUID, token: str) -> tuple[UUID, UUID]:
    """Descobre o tenant dono do agendamento validando simultaneamente id e token."""
    with unsafe_session_without_tenant("lookup booking tenant by token") as sys_sess:
        stmt = select(Booking.professional_id).where(
            Booking.id == booking_id,
            Booking.management_token == token.strip(),
        )
        prof_id = sys_sess.scalar(stmt)
        if not prof_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Agendamento não encontrado ou link de acesso inválido.",
            )
        return booking_id, prof_id


def _build_booking_service(session, professional_id: UUID) -> BookingService:
    return BookingService(
        booking_repo=BookingRepository(session, professional_id),
        session_repo=SessionRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
    )


def _build_agenda_service(session, professional_id: UUID) -> AgendaService:
    session_repo = SessionRepository(session, professional_id)
    sale_item_repo = SaleItemRepository(session, professional_id)
    sale_repo = SaleRepository(session, professional_id)
    procedure_repo = ProcedureRepository(session, professional_id)
    patient_repo = PatientRepository(session, professional_id)
    booking_repo = BookingRepository(session, professional_id)
    return_opp_repo = ReturnOpportunityRepository(session, professional_id)
    prof_repo = ProfessionalRepository(session, professional_id)
    financial_settings_repo = FinancialSettingsRepository(session, professional_id)

    session_svc = SessionService(
        session_repo=session_repo,
        sale_item_repo=sale_item_repo,
        sale_repo=sale_repo,
        procedure_repo=procedure_repo,
        patient_repo=patient_repo,
        booking_repo=booking_repo,
        return_opportunity_repo=return_opp_repo,
        professional_repo=prof_repo,
    )
    fin_svc = FinancialSettingsService(financial_settings_repo)
    return AgendaService(
        session_service=session_svc,
        financial_settings_service=fin_svc,
        professional_repo=prof_repo,
        work_day_repo=WorkDayRepository(session, professional_id),
        block_repo=ScheduleBlockRepository(session, professional_id),
    )


PUBLIC_BOOKING_CLOSED_DETAIL = (
    "A agenda online desta profissional ainda não está aberta. "
    "Para marcar, entre em contato direto com a profissional."
)


def public_booking_open(session, prof_id: UUID) -> bool:
    """O link público só aceita reservas depois que a profissional salva o horário.

    Sem horário salvo, a grade cairia na janela padrão em todos os dias, domingo
    incluído, e a paciente marcaria num dia sem atendimento.
    """
    return bool(WorkDayRepository(session, prof_id).list_all())


def _ensure_booking_open(session, prof_id: UUID) -> None:
    if not public_booking_open(session, prof_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=PUBLIC_BOOKING_CLOSED_DETAIL,
        )


def _ensure_slot_available(
    session,
    prof_id: UUID,
    when_utc: datetime,
    tz: ZoneInfo,
    exclude_booking_id: UUID | None = None,
    procedure_id: UUID | None = None,
) -> None:
    """Só aceita horários que a grade da profissional realmente oferece.

    Sem isto o endpoint público aceitava qualquer instante (03h, ou 10h01 em
    cima de uma sessão das 10h): o conflito antigo só detectava igualdade exata.
    """
    local = when_utc.astimezone(tz)
    slots, _ = _build_agenda_service(session, prof_id).get_free_slots(
        local.date(), exclude_item_id=exclude_booking_id, procedure_id=procedure_id
    )
    if local.time().replace(second=0, microsecond=0) not in slots:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Desculpe, este horário acabou de ser ocupado ou não está disponível. Por favor escolha outro.",
        )


def _whatsapp_digits(*candidates: str | None) -> str | None:
    """Primeiro telefone válido (profissional, depois clínica), só dígitos para o wa.me."""
    for raw in candidates:
        if not raw:
            continue
        try:
            return normalize_br_phone(raw).lstrip("+")
        except InvalidPhoneError:
            continue
    return None


@router.get("/agenda/{slug}", response_model=PublicProfessionalInfo)
def get_public_agenda_profile(
    slug: str, _rate_limit: PublicQueryRateLimit
) -> PublicProfessionalInfo:
    """Retorna dados públicos da profissional e a lista de procedimentos disponíveis."""
    prof_id, prof_name, prof_bio, prof_slug, prof_avatar, prof_specialty = _resolve_slug(slug)

    with tenant_session(prof_id) as session:
        prof = ProfessionalRepository(session, prof_id).get_by_id(prof_id)
        clinic = (
            ClinicRepository(session).get_by_id(prof.clinic_id)
            if prof and prof.clinic_id
            else None
        )
        clinic_name = clinic.name if clinic else None
        proc_repo = ProcedureRepository(session, prof_id)
        # Lista somente serviços ativos
        stmt = (
            proc_repo._scoped()
            .where(
                Procedure.is_active.is_(True), Procedure.type == ProcedureType.SERVICE
            )
            .order_by(Procedure.name.asc())
        )
        procedures = list(session.scalars(stmt))

        proc_out = [
            PublicProcedureOut(
                id=p.id,
                name=p.name,
                price=p.price,
                return_interval_days=p.return_interval_days,
                duration_minutes=p.duration_minutes,
                session_plan=p.session_plan.value,
                image_url=p.image_url,
                description=p.description,
                preparation=p.preparation,
                aftercare=p.aftercare,
            )
            for p in procedures
        ]
        # Dúvidas frequentes ativas; as ligadas a procedimento inativo não aparecem.
        visible_ids = {p.id for p in procedures}
        faqs_out = [
            PublicFaqOut(
                id=f.id, question=f.question, answer=f.answer, procedure_id=f.procedure_id
            )
            for f in AssistantFaqRepository(session, prof_id).list_ordered(only_active=True)
            if f.procedure_id is None or f.procedure_id in visible_ids
        ]

        return PublicProfessionalInfo(
            name=prof_name,
            slug=prof_slug,
            bio=prof_bio,
            avatar_url=prof_avatar,
            specialty=prof_specialty,
            practicing_since=prof.practicing_since if prof else None,
            credentials=prof.credentials if prof else None,
            service_area=prof.service_area if prof else None,
            reviews_url=prof.reviews_url if prof else None,
            instagram_handle=prof.instagram_handle if prof else None,
            address=prof.address if prof else None,
            cancellation_policy=prof.cancellation_policy if prof else None,
            payment_methods=prof.payment_methods if prof else None,
            whatsapp=_whatsapp_digits(prof.phone if prof else None, clinic.phone if clinic else None),
            clinic_name=clinic_name,
            procedures=proc_out,
            faqs=faqs_out,
            booking_open=public_booking_open(session, prof_id),
        )


@router.get("/agenda/{slug}/slots", response_model=list[str])
def get_public_slots(
    slug: str,
    target_date: date = Query(..., alias="date"),
    procedure_id: UUID | None = Query(default=None),
    _rate_limit: PublicQueryRateLimit = None,
) -> list[str]:
    """Retorna horários disponíveis no dia para agendamento público."""
    prof_id, *_ = _resolve_slug(slug)

    with tenant_session(prof_id) as session:
        prof = ProfessionalRepository(session, prof_id).get_by_id(prof_id)
        tz_name = prof.timezone if prof and prof.timezone else "America/Sao_Paulo"
        # I4: "hoje" é o dia da profissional, não o do servidor.
        if target_date < today_in_timezone(tz_name):
            return []
        if not public_booking_open(session, prof_id):
            return []
        agenda_svc = _build_agenda_service(session, prof_id)
        slots, _ = agenda_svc.get_free_slots(target_date, procedure_id=procedure_id)
        return [s.strftime("%H:%M") for s in slots]


def _normalize_to_utc(dt: datetime, tz: ZoneInfo) -> datetime:
    """Normaliza um datetime para UTC.
    Se naive (sem tzinfo), assume o fuso horário da profissional.
    Se aware (com tzinfo), converte diretamente para UTC.
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=tz).astimezone(UTC)
    return dt.astimezone(UTC)


@router.post(
    "/agenda/{slug}/bookings",
    response_model=PublicBookingOut,
    status_code=status.HTTP_201_CREATED,
)
def create_public_booking(
    slug: str,
    body: PublicBookingCreate,
    _rate_limit: PublicBookingRateLimit,
    background: BackgroundTasks,
) -> PublicBookingOut:
    """Cria um agendamento público sem necessidade de senha para o paciente."""
    prof_id, prof_name, _, prof_slug, *_ = _resolve_slug(slug)

    with tenant_session(prof_id) as session:
        prof_model = ProfessionalRepository(session, prof_id).get_by_id(prof_id)
        tz_name = prof_model.timezone if prof_model and prof_model.timezone else "America/Sao_Paulo"
        tz = ZoneInfo(tz_name)

        scheduled_utc = _normalize_to_utc(body.scheduled_at, tz)

        if scheduled_utc <= datetime.now(UTC):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O horário de agendamento deve ser futuro.",
            )

        # Valida se o procedimento existe e está ativo
        proc_repo = ProcedureRepository(session, prof_id)
        proc = proc_repo.get(body.procedure_id)
        if not proc or not proc.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Procedimento selecionado não encontrado ou inativo.",
            )

        # A-04: Trava o registro do profissional para serializar criação concorrente de bookings
        session.execute(
            select(Professional.id).where(Professional.id == prof_id).with_for_update()
        )

        _ensure_booking_open(session, prof_id)
        _ensure_slot_available(session, prof_id, scheduled_utc, tz, procedure_id=proc.id)

        booking_svc = _build_booking_service(session, prof_id)

        # Checa conflito estrito para auto-agendamento de bio
        session_conflicts = booking_svc._sessions.find_conflicts(scheduled_utc)
        booking_conflicts = booking_svc._bookings.find_conflicts(scheduled_utc)
        if session_conflicts or booking_conflicts:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Desculpe, este horário acabou de ser ocupado. Por favor escolha outro.",
            )

        booking_create = BookingCreate(
            patient_name_hint=body.patient_name.strip(),
            patient_phone=body.patient_phone.strip(),
            procedure_id=body.procedure_id,
            scheduled_at=scheduled_utc,
            note=body.note.strip() if body.note else None,
            patient_consent_whatsapp=body.patient_consent_whatsapp,
        )

        try:
            booking, _ = booking_svc.create(booking_create)
        except IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Desculpe, este horário acabou de ser ocupado. Por favor escolha outro.",
            ) from None

        # A-09: Medir se alguém agenda pelo link público
        event_repo = EventRepository(session, prof_id)
        event_svc = EventService(event_repo)
        event_svc.track(EventName.PUBLIC_BOOKING_CREATED, payload={"booking_id": str(booking.id)})
        event_svc.track_first(EventName.FIRST_PUBLIC_BOOKING_RECEIVED, payload={"booking_id": str(booking.id)})
        # Push roda depois da resposta (e do commit): falha dele não afeta a paciente.
        background.add_task(
            notify_new_booking,
            prof_id,
            body.patient_name.strip(),
            proc.name,
            booking.scheduled_at,
        )

        return PublicBookingOut(
            id=booking.id,
            professional_name=prof_name,
            professional_slug=prof_slug,
            patient_name=booking.patient_name_hint
            or (booking.patient.name if booking.patient else body.patient_name),
            patient_phone=booking.patient_phone,
            procedure_id=proc.id,
            procedure_name=proc.name,
            procedure_price=proc.price,
            duration_minutes=proc.duration_minutes,
            scheduled_at=booking.scheduled_at,
            status=booking.status,
            note=booking.note,
            management_token=booking.management_token,
        )


@router.get("/bookings/{booking_id}", response_model=PublicBookingOut)
def get_public_booking(
    booking_id: UUID,
    token: BookingToken,
    _rate_limit: PublicQueryRateLimit = None,
) -> PublicBookingOut:
    """Visualiza os detalhes do agendamento usando o link com token privado."""
    _, prof_id = _resolve_booking_tenant(booking_id, token)

    with tenant_session(prof_id) as session:
        booking_svc = _build_booking_service(session, prof_id)
        booking = booking_svc.get_by_token(booking_id, token)

        prof = ProfessionalRepository(session, prof_id).get_by_id(prof_id)

        return PublicBookingOut(
            id=booking.id,
            professional_name=prof.name if prof else "Profissional",
            professional_slug=prof.slug if prof else None,
            patient_name=booking.patient_name_hint
            or (booking.patient.name if booking.patient else "Paciente"),
            patient_phone=booking.patient_phone,
            procedure_id=booking.procedure_id,
            procedure_name=booking.procedure.name if booking.procedure else None,
            procedure_price=booking.procedure.price if booking.procedure else None,
            duration_minutes=booking.procedure.duration_minutes if booking.procedure else None,
            scheduled_at=booking.scheduled_at,
            status=booking.status,
            note=booking.note,
            management_token=booking.management_token,
        )


@router.patch("/bookings/{booking_id}/reschedule", response_model=PublicBookingOut)
def reschedule_public_booking(
    booking_id: UUID,
    body: PublicBookingReschedule,
    token: BookingToken,
    _rate_limit: PublicBookingRateLimit = None,
) -> PublicBookingOut:
    """Remarca a data/horário ou procedimento do agendamento pelo próprio paciente."""
    _, prof_id = _resolve_booking_tenant(booking_id, token)

    with tenant_session(prof_id) as session:
        booking_svc = _build_booking_service(session, prof_id)

        if body.procedure_id:
            proc = ProcedureRepository(session, prof_id).get(body.procedure_id)
            if not proc or not proc.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Procedimento selecionado inválido ou inativo.",
                )

        try:
            prof_model = ProfessionalRepository(session, prof_id).get_by_id(prof_id)
            tz_name = prof_model.timezone if prof_model and prof_model.timezone else "America/Sao_Paulo"
            tz = ZoneInfo(tz_name)

            new_time_utc = _normalize_to_utc(body.scheduled_at, tz) if body.scheduled_at else None
            if new_time_utc is not None:
                _ensure_booking_open(session, prof_id)
                current = booking_svc._bookings.get_by_id(booking_id)
                _ensure_slot_available(
                    session,
                    prof_id,
                    new_time_utc,
                    tz,
                    exclude_booking_id=booking_id,
                    procedure_id=body.procedure_id or (current.procedure_id if current else None),
                )

            booking = booking_svc.reschedule_by_token(
                booking_id=booking_id,
                token=token,
                new_time=new_time_utc,
                new_procedure_id=body.procedure_id,
                note=body.note,
            )
        except BookingConflictError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            ) from exc
        except BookingInvalidStateError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        prof = ProfessionalRepository(session, prof_id).get_by_id(prof_id)

        return PublicBookingOut(
            id=booking.id,
            professional_name=prof.name if prof else "Profissional",
            professional_slug=prof.slug if prof else None,
            patient_name=booking.patient_name_hint
            or (booking.patient.name if booking.patient else "Paciente"),
            patient_phone=booking.patient_phone,
            procedure_id=booking.procedure_id,
            procedure_name=booking.procedure.name if booking.procedure else None,
            procedure_price=booking.procedure.price if booking.procedure else None,
            duration_minutes=booking.procedure.duration_minutes if booking.procedure else None,
            scheduled_at=booking.scheduled_at,
            status=booking.status,
            note=booking.note,
            management_token=booking.management_token,
        )


@router.post("/bookings/{booking_id}/cancel", response_model=PublicBookingOut)
def cancel_public_booking(
    booking_id: UUID,
    token: BookingToken,
    _rate_limit: PublicBookingRateLimit = None,
) -> PublicBookingOut:
    """Cancela o agendamento pelo próprio paciente via link com token privado."""
    _, prof_id = _resolve_booking_tenant(booking_id, token)

    with tenant_session(prof_id) as session:
        booking_svc = _build_booking_service(session, prof_id)

        try:
            booking = booking_svc.cancel_by_token(booking_id, token)
        except BookingInvalidStateError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        prof = ProfessionalRepository(session, prof_id).get_by_id(prof_id)

        return PublicBookingOut(
            id=booking.id,
            professional_name=prof.name if prof else "Profissional",
            professional_slug=prof.slug if prof else None,
            patient_name=booking.patient_name_hint
            or (booking.patient.name if booking.patient else "Paciente"),
            patient_phone=booking.patient_phone,
            procedure_id=booking.procedure_id,
            procedure_name=booking.procedure.name if booking.procedure else None,
            procedure_price=booking.procedure.price if booking.procedure else None,
            duration_minutes=booking.procedure.duration_minutes if booking.procedure else None,
            scheduled_at=booking.scheduled_at,
            status=booking.status,
            note=booking.note,
            management_token=booking.management_token,
        )


# ---------------------------------------------------------------------------
# Assistente da página pública, fase 1 (BACKLOG_ASSISTENTE_HIBRIDO.md)
# ---------------------------------------------------------------------------


# Retenção das dúvidas do chat (AST-S4, LGPD): apagadas ao gravar uma nova.
ASSISTANT_RETENTION = timedelta(days=90)


def _assistant_provider() -> JsonChatProvider | None:
    """Ponto único para o provedor do assistente (os testes trocam por um falso)."""
    return build_assistant_provider(settings)


def _clinic_ctx(info: PublicProfessionalInfo) -> ClinicCtx:
    """O que a IA lê é exatamente o que a paciente vê na página pública."""
    return ClinicCtx(
        name=info.clinic_name or info.name,
        procedures=[
            ProcedureCtx(
                id=str(p.id),
                name=p.name,
                price=p.price,
                duration_minutes=p.duration_minutes,
                multiple_sessions=p.session_plan == "MULTIPLE",
                description=p.description,
                preparation=p.preparation,
                aftercare=p.aftercare,
            )
            for p in info.procedures
        ],
        faqs=[
            FaqCtx(
                id=str(f.id),
                question=f.question,
                answer=f.answer,
                procedure_id=str(f.procedure_id) if f.procedure_id else None,
            )
            for f in info.faqs
        ],
        address=info.address,
        payment_methods=info.payment_methods,
        cancellation_policy=info.cancellation_policy,
        booking_open=info.booking_open,
    )


@router.post(
    "/agenda/{slug}/assistant/questions",
    status_code=status.HTTP_201_CREATED,
    response_model=PublicQuestionOut,
)
def create_assistant_question(
    slug: str,
    body: PublicQuestionIn,
    _rate_limit: PublicQuestionRateLimit,
    background: BackgroundTasks,
) -> PublicQuestionOut:
    """Dúvida escrita no campo livre do chat (AST-G3).

    O texto é mascarado (telefone, CPF, e-mail) antes de tudo (AST-S2). Se a
    clínica tem a IA ligada no super-admin (DEC-08), a IA tenta responder com o
    conteúdo da página; senão, ou se ela não souber, a dúvida fica registrada e
    a profissional é avisada, como na fase 1.
    """
    prof_id, *_ = _resolve_slug(slug)
    _limit_professional(
        _question_per_professional_limiter,
        prof_id,
        "Muitas dúvidas chegando agora. Fale com a profissional pelo WhatsApp.",
    )
    text = mask_personal_data(body.text)

    with tenant_session(prof_id) as session:
        prof = ProfessionalRepository(session, prof_id).get_by_id(prof_id)
        clinic_id = prof.clinic_id if prof else None
        tz_name = prof.timezone if prof else "America/Sao_Paulo"
        clinic = ClinicRepository(session).get_by_id(clinic_id) if clinic_id else None
        enabled = bool(clinic and clinic.assistant_ai_enabled)
        monthly_cap = clinic.assistant_ai_monthly_cap if clinic else 0

    outcome = AiOutcome(status="off")
    if enabled and clinic_id is not None:
        with unsafe_session_without_tenant("assistant ai monthly cap") as sys_sess:
            used = clinic_ai_usage(sys_sess, clinic_id, month_start_utc(tz_name))["answered"]
        # Chamada à IA fora de qualquer transação: pode levar segundos.
        info = get_public_agenda_profile(slug, None)
        outcome = answer_question(
            text,
            _clinic_ctx(info),
            enabled=True,
            monthly_cap=monthly_cap,
            used_this_month=used,
            provider=_assistant_provider(),
        )
        can_book = info.booking_open
    else:
        can_book = True

    answer = outcome.answer if outcome.answered else None
    with tenant_session(prof_id) as session:
        repo = AssistantQuestionRepository(session, prof_id)
        repo.add(
            AssistantQuestion(
                clinic_id=clinic_id,
                text=text,
                origin=body.origin,
                status=None if outcome.status == "off" else outcome.status,
                answer=answer.text if answer else None,
                answer_category=outcome.answer.category if outcome.answer else None,
                answer_procedure_id=(
                    UUID(answer.procedure_id) if answer and answer.procedure_id else None
                ),
                reject_reason=outcome.reject_reason,
                tokens_in=outcome.tokens_in or None,
                tokens_out=outcome.tokens_out or None,
            )
        )
        repo.purge_older_than(datetime.now(UTC) - ASSISTANT_RETENTION)
        payload = {"origin": body.origin}
        if outcome.status != "off":
            payload["ai_status"] = outcome.status
        EventService(EventRepository(session, prof_id)).track(
            EventName.ASSISTANT_QUESTION_SENT, payload=payload
        )

    if answer is None:
        # Só avisa quando a IA não respondeu: se respondeu, não precisa tirar a
        # profissional do atendimento (a resposta fica no painel para revisão).
        background.add_task(notify_new_question, prof_id, text)
        return PublicQuestionOut()
    return PublicQuestionOut(
        answer=PublicAiAnswerOut(
            text=answer.text,
            procedure_id=UUID(answer.procedure_id) if answer.procedure_id else None,
            can_book=can_book,
        )
    )


@router.post(
    "/agenda/{slug}/assistant/events",
    status_code=status.HTTP_204_NO_CONTENT,
)
def track_assistant_event(
    slug: str,
    body: PublicEventIn,
    _rate_limit: AssistantEventRateLimit,
) -> None:
    """Telemetria do chat (AST-M1): só nomes e detalhes de uma lista fixa."""
    prof_id, *_ = _resolve_slug(slug)
    _limit_professional(
        _assistant_event_per_professional_limiter, prof_id, "Muitas solicitações. Aguarde um instante."
    )
    payload: dict[str, str] = {}
    if body.origin:
        payload["origin"] = body.origin
    if body.detail:
        payload["detail"] = body.detail
    if body.procedure_id:
        payload["procedure_id"] = str(body.procedure_id)

    with tenant_session(prof_id) as session:
        EventService(EventRepository(session, prof_id)).track(
            EventName(body.name), payload=payload or None
        )
