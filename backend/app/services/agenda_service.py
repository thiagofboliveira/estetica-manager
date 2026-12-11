"""AgendaService — Épico A, "Modo Ocupado" (roadmap 2026-09-02).

Camada de orquestração fina: pega a agenda do dia já combinada
(sessions + bookings) de SessionService.get_agenda, converte para o
formato PURO de domain/agenda/free_slots.py, e monta a mensagem pronta
pro WhatsApp com app.domain.messaging.templates.
"""

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from app.domain.agenda.free_slots import (
    Blocked,
    Occupied,
    WorkWindow,
    compute_free_slots,
    drop_past_slots,
)
from app.domain.messaging.templates import build_free_slots_message, day_label
from app.repositories.professional import ProfessionalRepository
from app.repositories.schedule import ScheduleBlockRepository, WorkDayRepository
from app.services.financial_settings_service import FinancialSettingsService
from app.services.session_service import SessionService


class AgendaService:
    def __init__(
        self,
        session_service: SessionService,
        financial_settings_service: FinancialSettingsService,
        professional_repo: ProfessionalRepository,
        work_day_repo: WorkDayRepository | None = None,
        block_repo: ScheduleBlockRepository | None = None,
    ) -> None:
        self._work_days = work_day_repo
        self._blocks = block_repo
        self._sessions = session_service
        self._financial_settings = financial_settings_service
        self._professionals = professional_repo

    def get_free_slots(
        self,
        day: date,
        exclude_item_id: UUID | None = None,
        procedure_id: UUID | None = None,
    ) -> tuple[list, str]:
        settings = self._financial_settings.get_or_create_default()
        professional = self._professionals.get_current()
        tz = ZoneInfo(professional.timezone)

        start, end = settings.work_start_time, settings.work_end_time
        blocked: list[Blocked] = []
        # Horário por dia da semana (RA-04). Sem configuração, vale a janela padrão.
        work_day = self._work_days.get_by_weekday(day.weekday()) if self._work_days else None
        if work_day is not None:
            if not work_day.is_open:
                return [], ""  # dia fechado: nada é oferecido
            start, end = work_day.start_time, work_day.end_time
            if work_day.break_start is not None and work_day.break_end is not None:
                blocked.append(Blocked(work_day.break_start, work_day.break_end))
        blocked += self._blocked_intervals(day, tz)

        window = WorkWindow(
            start=start,
            end=end,
            slot_minutes=settings.slot_duration_minutes,
            buffer_minutes=settings.buffer_minutes,
        )

        agenda_items = self._sessions.get_agenda(day, day)
        occupied = [
            Occupied(
                start=item.scheduled_at.astimezone(tz).time(),
                minutes=item.duration_minutes,
            )
            for item in agenda_items
            # Ao remarcar, o próprio agendamento não pode bloquear o novo horário.
            if exclude_item_id is None or item.id != exclude_item_id
        ]

        slots = compute_free_slots(
            occupied=occupied,
            window=window,
            duration_minutes=self._duration_of(procedure_id),
            blocked=blocked,
        )
        # Horário que já passou nunca é "livre": o Modo Ocupado e a página
        # pública ofereciam o dia inteiro mesmo às 18h.
        slots = drop_past_slots(slots, day=day, now_local=datetime.now(tz))
        today_local = datetime.now(tz).date()
        message = (
            build_free_slots_message(slots, label=day_label(day, today_local)) if slots else ""
        )
        return slots, message

    def _blocked_intervals(self, day: date, tz: ZoneInfo) -> list[Blocked]:
        """Bloqueios avulsos (folga, feriado) recortados ao dia local da profissional (I4)."""
        if self._blocks is None:
            return []
        day_start = datetime.combine(day, time.min, tzinfo=tz)
        day_end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
        result: list[Blocked] = []
        for b in self._blocks.overlapping(day_start.astimezone(UTC), day_end.astimezone(UTC)):
            s = max(b.starts_at.astimezone(tz), day_start)
            e = min(b.ends_at.astimezone(tz), day_end)
            result.append(Blocked(s.time(), time.max if e >= day_end else e.time()))
        return result

    def _duration_of(self, procedure_id: UUID | None) -> int | None:
        """Duração do procedimento pedido; None cai na duração padrão da agenda."""
        if procedure_id is None:
            return None
        proc = self._sessions._procedures.get(procedure_id)
        return proc.duration_minutes if proc else None
