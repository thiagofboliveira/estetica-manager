"""Épico A — "Modo Ocupado" (MVP pós-validação, roadmap 2026-09-02).

PURO: sem SQLAlchemy, sem FastAPI, sem I/O. Calcula os horários livres
de um dia a partir da janela de trabalho configurada e dos compromissos
já ocupados (sessions + bookings, que o caller já buscou combinados via
SessionService.get_agenda).

Duração: o procedimento pode declarar a sua (`Occupied.minutes`); quem não
declara ocupa `slot_minutes`, a duração padrão da janela. Quem pede horário
informa a duração do que quer encaixar (`duration_minutes`): um atendimento de
90 min só é oferecido onde cabem 90 min livres.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


@dataclass(frozen=True)
class WorkWindow:
    start: time
    end: time
    slot_minutes: int
    buffer_minutes: int


@dataclass(frozen=True)
class Blocked:
    """Intervalo em que não se atende (almoço, bloqueio avulso). Sem buffer: é exato."""

    start: time
    end: time


@dataclass(frozen=True)
class Occupied:
    start: time
    # None = duração padrão da janela (WorkWindow.slot_minutes).
    minutes: int | None = None


def compute_free_slots(
    *,
    occupied: list[Occupied],
    window: WorkWindow,
    duration_minutes: int | None = None,
    blocked: list[Blocked] | None = None,
) -> list[time]:
    """Horários livres. A grade anda de `slot_minutes` em `slot_minutes`; cada
    horário oferecido precisa caber inteiro (`duration_minutes`, padrão =
    `slot_minutes`) sem encostar nos compromissos nem no fim do expediente."""
    anchor = date(2000, 1, 1)
    slot_delta = timedelta(minutes=window.slot_minutes)
    need_delta = timedelta(minutes=duration_minutes or window.slot_minutes)
    buffer_delta = timedelta(minutes=window.buffer_minutes)

    cursor = datetime.combine(anchor, window.start)
    end_dt = datetime.combine(anchor, window.end)

    blocked_ranges = [
        (
            datetime.combine(anchor, o.start) - buffer_delta,
            datetime.combine(anchor, o.start)
            + timedelta(minutes=o.minutes or window.slot_minutes)
            + buffer_delta,
        )
        for o in occupied
    ]

    blocked_ranges += [
        (datetime.combine(anchor, b.start), datetime.combine(anchor, b.end))
        for b in blocked or []
    ]

    slots: list[time] = []
    while cursor + need_delta <= end_dt:
        slot_end = cursor + need_delta
        overlaps = any(
            cursor < blocked_end and slot_end > blocked_start
            for blocked_start, blocked_end in blocked_ranges
        )
        if not overlaps:
            slots.append(cursor.time())
        cursor += slot_delta

    return slots


def drop_past_slots(slots: list[time], *, day: date, now_local: datetime) -> list[time]:
    """Descarta horários que já passaram (só afeta o dia de hoje).

    `now_local` é "agora" no fuso da profissional (I4): comparar em UTC faria
    o horário das 22h de São Paulo parecer do dia seguinte. Quem consulta
    dias futuros recebe a lista inteira; dias passados não têm horário livre.
    """
    if day < now_local.date():
        return []
    if day > now_local.date():
        return slots
    return [s for s in slots if s > now_local.time()]
