"""Horário de funcionamento por dia da semana e bloqueios avulsos (folga, feriado).

Sem linhas em `work_days` a profissional segue na janela global de
`financial_settings` (comportamento anterior). Os bloqueios são instantes UTC (I4);
"folga o dia todo" é um bloqueio do dia local inteiro.
"""

from datetime import datetime, time

from sqlalchemy import CheckConstraint, String, Time, UniqueConstraint
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantModel


class WorkDay(TenantModel):
    __tablename__ = "work_days"
    __table_args__ = (
        UniqueConstraint("professional_id", "weekday", name="uq_work_days_weekday"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_work_days_weekday"),
        CheckConstraint("end_time > start_time", name="ck_work_days_hours"),
        CheckConstraint(
            "(break_start IS NULL AND break_end IS NULL) OR "
            "(break_start IS NOT NULL AND break_end IS NOT NULL AND break_end > break_start)",
            name="ck_work_days_break",
        ),
    )

    weekday: Mapped[int] = mapped_column(nullable=False)  # 0 = segunda ... 6 = domingo
    is_open: Mapped[bool] = mapped_column(default=True, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    break_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    break_end: Mapped[time | None] = mapped_column(Time, nullable=True)


class ScheduleBlock(TenantModel):
    __tablename__ = "schedule_blocks"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ck_schedule_blocks_range"),
    )

    starts_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(120), nullable=True)


__all__ = ["ScheduleBlock", "WorkDay"]
