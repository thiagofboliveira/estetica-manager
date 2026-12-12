"""Linha do tempo da paciente (RC-01) — montagem PURA dos eventos.

Sem SQLAlchemy/FastAPI: o service lê os fatos (já filtrados por tenant
nos repositórios), converte em *Fact e esta função só ordena e pagina.

O sistema NÃO armazena mensagens de WhatsApp; portanto elas nunca
aparecem aqui (a tela avisa isso).

Dinheiro só aparece em SALE (I5) e como Decimal (I1) — a camada de
schema serializa como string. Instantes são sempre UTC aware (I4).
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal
from enum import StrEnum
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.money import format_brl

DEFAULT_LIMIT = 50


class TimelineEventType(StrEnum):
    SESSION = "SESSION"
    SALE = "SALE"
    BOOKING = "BOOKING"
    ANAMNESIS = "ANAMNESIS"
    PHOTO = "PHOTO"
    LOYALTY = "LOYALTY"


@dataclass(frozen=True)
class TimelineEvent:
    type: TimelineEventType
    occurred_at: datetime
    title: str
    detail: str | None
    amount: Decimal | None
    status: str | None
    ref_id: UUID


@dataclass(frozen=True)
class SessionFact:
    id: UUID
    status: str
    procedure_name: str
    sequence_number: int
    total_sessions: int
    scheduled_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime


@dataclass(frozen=True)
class SaleFact:
    id: UUID
    status: str
    gross_amount: Decimal
    payment_method: str
    installments: int
    procedure_names: list[str]
    sold_at: date
    created_at: datetime
    # (forma, parcelas, valor) de cada forma, na venda dividida (RV-02). Vazio = uma forma só.
    payments: tuple[tuple[str, int, Decimal], ...] = ()


@dataclass(frozen=True)
class BookingFact:
    id: UUID
    scheduled_at: datetime
    procedure_name: str | None


@dataclass(frozen=True)
class AnamnesisFact:
    id: UUID
    submitted_at: datetime
    has_risk_alerts: bool


@dataclass(frozen=True)
class PhotoFact:
    id: UUID
    photo_type: str
    captured_at: datetime
    procedure_name: str | None


@dataclass(frozen=True)
class LoyaltyFact:
    id: UUID
    transaction_type: str
    points: int
    description: str
    created_at: datetime


_PAYMENT_LABELS = {
    "PIX": "Pix",
    "DEBIT": "Débito",
    "CREDIT": "Crédito",
    "CASH": "Dinheiro",
    "TRANSFER": "Transferência",
}


def _payment_label(method: str, installments: int) -> str:
    label = _PAYMENT_LABELS.get(method, method)
    return f"{label} em {installments}x" if method == "CREDIT" and installments > 1 else label


def _aware(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def sale_occurred_at(sold_at: date, created_at: datetime, tz_name: str) -> datetime:
    """Instante de uma venda. `sold_at` é só uma DATA (dia local da
    profissional). Se o registro foi criado nesse mesmo dia local, o
    instante real (created_at) é preciso; se a venda foi lançada com
    data retroativa, usa meio-dia local daquele dia (nunca inventa uma
    hora de madrugada que jogaria o evento no dia errado)."""
    created = _aware(created_at)
    tz = ZoneInfo(tz_name)
    if created.astimezone(tz).date() == sold_at:
        return created
    return datetime.combine(sold_at, time(12, 0), tzinfo=tz).astimezone(UTC)


def _join_names(names: list[str]) -> str:
    return ", ".join(dict.fromkeys(n for n in names if n))


def session_event(f: SessionFact) -> TimelineEvent | None:
    """PENDING (saldo de pacote sem data) e EXPIRED não são fatos
    ocorridos na vida da paciente — ficam fora."""
    if f.status in ("PENDING", "EXPIRED"):
        return None
    if f.status == "COMPLETED":
        when = f.completed_at or f.scheduled_at or f.updated_at
        prefix = "Atendimento concluído"
    elif f.status == "NO_SHOW":
        when = f.scheduled_at or f.updated_at
        prefix = "Faltou ao atendimento"
    elif f.status == "CANCELLED":
        when = f.scheduled_at or f.updated_at
        prefix = "Atendimento cancelado"
    else:  # SCHEDULED / CONFIRMED
        when = f.scheduled_at or f.updated_at
        prefix = "Atendimento confirmado" if f.status == "CONFIRMED" else "Atendimento agendado"
    detail = (
        f"Sessão {f.sequence_number} de {f.total_sessions}"
        if f.total_sessions > 1
        else None
    )
    return TimelineEvent(
        type=TimelineEventType.SESSION,
        occurred_at=_aware(when),
        title=f"{prefix}: {f.procedure_name}",
        detail=detail,
        amount=None,  # I5: dinheiro nunca na sessão
        status=f.status,
        ref_id=f.id,
    )


def sale_event(f: SaleFact, tz_name: str) -> TimelineEvent:
    prefix = {
        "CANCELLED": "Venda cancelada",
        "REFUNDED": "Venda estornada",
    }.get(f.status, "Venda")
    names = _join_names(f.procedure_names)
    if f.payments:
        method = " + ".join(
            f"{_payment_label(m, n)} {format_brl(a)}" for m, n, a in f.payments
        )
    else:
        method = _payment_label(f.payment_method, f.installments)
    return TimelineEvent(
        type=TimelineEventType.SALE,
        occurred_at=sale_occurred_at(f.sold_at, f.created_at, tz_name),
        title=f"{prefix}: {names}" if names else prefix,
        detail=f"Pagamento: {method}",
        amount=f.gross_amount,
        status=f.status,
        ref_id=f.id,
    )


def booking_event(f: BookingFact) -> TimelineEvent:
    title = "Reserva de horário"
    if f.procedure_name:
        title = f"{title}: {f.procedure_name}"
    return TimelineEvent(
        type=TimelineEventType.BOOKING,
        occurred_at=_aware(f.scheduled_at),
        title=title,
        detail="Ainda não virou atendimento",
        amount=None,
        status="SCHEDULED",
        ref_id=f.id,
    )


def anamnesis_event(f: AnamnesisFact) -> TimelineEvent:
    # Só o indicador de risco — as respostas (dado de saúde) não saem aqui.
    return TimelineEvent(
        type=TimelineEventType.ANAMNESIS,
        occurred_at=_aware(f.submitted_at),
        title="Ficha de anamnese preenchida",
        detail="Atenção: a ficha tem alerta de risco" if f.has_risk_alerts else None,
        amount=None,
        status="RISK_ALERT" if f.has_risk_alerts else "OK",
        ref_id=f.id,
    )


def photo_event(f: PhotoFact) -> TimelineEvent:
    title = {
        "BEFORE": "Foto do antes",
        "AFTER": "Foto do depois",
    }.get(f.photo_type, "Foto de acompanhamento")
    return TimelineEvent(
        type=TimelineEventType.PHOTO,
        occurred_at=_aware(f.captured_at),
        title=title,
        detail=f.procedure_name,
        amount=None,
        status=f.photo_type,
        ref_id=f.id,
    )


def loyalty_event(f: LoyaltyFact) -> TimelineEvent:
    n = abs(f.points)
    unit = "ponto" if n == 1 else "pontos"
    sign = "+" if f.points >= 0 else "-"
    return TimelineEvent(
        type=TimelineEventType.LOYALTY,
        occurred_at=_aware(f.created_at),
        title=f"{sign}{n} {unit} de fidelidade",
        detail=f.description or None,
        amount=None,
        status=f.transaction_type,
        ref_id=f.id,
    )


def sort_events(events: list[TimelineEvent]) -> list[TimelineEvent]:
    """Cronológica DECRESCENTE; empate resolvido por tipo e ref_id para
    a paginação ser estável entre chamadas."""
    return sorted(
        events,
        key=lambda e: (e.occurred_at, e.type.value, str(e.ref_id)),
        reverse=True,
    )


def paginate(
    events: list[TimelineEvent], *, limit: int = DEFAULT_LIMIT, offset: int = 0
) -> tuple[list[TimelineEvent], bool]:
    """Ordena e fatia. Devolve (página, has_more)."""
    ordered = sort_events(events)
    page = ordered[offset : offset + limit]
    return page, len(ordered) > offset + limit
