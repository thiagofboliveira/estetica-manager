"""Horário de funcionamento por dia, almoço, folgas e bloqueios avulsos (RA-04)."""

from datetime import UTC, datetime, time
from uuid import UUID

from app.models.work_schedule import ScheduleBlock, WorkDay
from app.repositories.schedule import ScheduleBlockRepository, WorkDayRepository
from app.schemas.schedule import BlockCreate, WorkDayOut, WorkHoursIn, WorkHoursOut
from app.services.financial_settings_service import FinancialSettingsService

SUNDAY = 6  # date.weekday(): segunda = 0


class BlockNotFoundError(Exception):
    pass


class ScheduleService:
    def __init__(
        self,
        work_days: WorkDayRepository,
        blocks: ScheduleBlockRepository,
        settings: FinancialSettingsService,
    ) -> None:
        self._days = work_days
        self._blocks = blocks
        self._settings = settings

    def get_hours(self) -> WorkHoursOut:
        rows = self._days.list_all()
        if rows:
            return WorkHoursOut(
                configured=True,
                days=[WorkDayOut.model_validate(r, from_attributes=True) for r in rows],
            )
        # Ainda não configurado: sugere a janela padrão de segunda a sábado, para a tela
        # abrir já preenchida (e salvar vira a configuração real). Domingo vem fechado:
        # quem só confirma a sugestão não abre o link num dia em que não atende.
        cfg = self._settings.get_or_create_default()
        default_start: time = cfg.work_start_time
        default_end: time = cfg.work_end_time
        return WorkHoursOut(
            configured=False,
            days=[
                WorkDayOut(
                    weekday=d,
                    is_open=d != SUNDAY,
                    start_time=default_start,
                    end_time=default_end,
                )
                for d in range(7)
            ],
        )

    def set_hours(self, dto: WorkHoursIn) -> WorkHoursOut:
        self._days.delete_all()
        for d in sorted(dto.days, key=lambda x: x.weekday):
            self._days.add(
                WorkDay(
                    weekday=d.weekday,
                    is_open=d.is_open,
                    start_time=d.start_time,
                    end_time=d.end_time,
                    break_start=d.break_start,
                    break_end=d.break_end,
                )
            )
        self._days._session.flush()
        return self.get_hours()

    def list_blocks(self) -> list[ScheduleBlock]:
        return self._blocks.upcoming(datetime.now(UTC))

    def add_block(self, dto: BlockCreate) -> ScheduleBlock:
        return self._blocks.add(
            ScheduleBlock(
                starts_at=dto.starts_at.astimezone(UTC),
                ends_at=dto.ends_at.astimezone(UTC),
                reason=dto.reason.strip() if dto.reason else None,
            )
        )

    def delete_block(self, block_id: UUID) -> None:
        block = self._blocks.get_by_id(block_id)
        if block is None:
            raise BlockNotFoundError()
        self._blocks._session.delete(block)
