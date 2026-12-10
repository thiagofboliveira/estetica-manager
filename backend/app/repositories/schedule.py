from datetime import datetime
from uuid import UUID

from app.models.work_schedule import ScheduleBlock, WorkDay
from app.repositories.base import TenantRepository


class WorkDayRepository(TenantRepository[WorkDay]):
    model = WorkDay

    def list_all(self) -> list[WorkDay]:
        return list(self._session.scalars(self._scoped().order_by(WorkDay.weekday)))

    def get_by_weekday(self, weekday: int) -> WorkDay | None:
        return self._session.scalar(self._scoped().where(WorkDay.weekday == weekday))

    def delete_all(self) -> None:
        for day in self.list_all():
            self._session.delete(day)
        self._session.flush()


class ScheduleBlockRepository(TenantRepository[ScheduleBlock]):
    model = ScheduleBlock

    def overlapping(self, start: datetime, end: datetime) -> list[ScheduleBlock]:
        """Bloqueios que tocam o intervalo [start, end)."""
        stmt = (
            self._scoped()
            .where(ScheduleBlock.starts_at < end, ScheduleBlock.ends_at > start)
            .order_by(ScheduleBlock.starts_at)
        )
        return list(self._session.scalars(stmt))

    def upcoming(self, since: datetime) -> list[ScheduleBlock]:
        """Bloqueios que ainda não terminaram (os passados não interessam à tela)."""
        stmt = (
            self._scoped()
            .where(ScheduleBlock.ends_at > since)
            .order_by(ScheduleBlock.starts_at)
        )
        return list(self._session.scalars(stmt))

    def get_by_id(self, block_id: UUID) -> ScheduleBlock | None:
        return self._session.scalar(self._scoped().where(ScheduleBlock.id == block_id))
