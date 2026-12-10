from datetime import datetime, time
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.base import InputSchema, OutputSchema


class WorkDayIn(InputSchema):
    weekday: int = Field(ge=0, le=6, description="0 = segunda ... 6 = domingo")
    is_open: bool = True
    start_time: time
    end_time: time
    break_start: time | None = None
    break_end: time | None = None

    @model_validator(mode="after")
    def _validate_consistency(self) -> "WorkDayIn":
        if self.end_time <= self.start_time:
            raise ValueError("O fim do expediente deve ser depois do início")
        if (self.break_start is None) != (self.break_end is None):
            raise ValueError("Informe o início e o fim do intervalo, ou nenhum dos dois")
        if self.break_start is not None and self.break_end is not None:
            if self.break_end <= self.break_start:
                raise ValueError("O fim do intervalo deve ser depois do início")
            if self.break_start < self.start_time or self.break_end > self.end_time:
                raise ValueError("O intervalo precisa estar dentro do expediente")
        return self


class WorkHoursIn(InputSchema):
    days: list[WorkDayIn] = Field(min_length=7, max_length=7)

    @model_validator(mode="after")
    def _validate_each_weekday_once(self) -> "WorkHoursIn":
        if sorted(d.weekday for d in self.days) != list(range(7)):
            raise ValueError("Envie os 7 dias da semana, uma vez cada")
        return self


class WorkDayOut(OutputSchema):
    weekday: int
    is_open: bool
    start_time: time
    end_time: time
    break_start: time | None = None
    break_end: time | None = None


class WorkHoursOut(OutputSchema):
    # False = ainda não configurado: vale a janela padrão da agenda em todos os dias.
    configured: bool
    days: list[WorkDayOut]


class BlockCreate(InputSchema):
    starts_at: datetime
    ends_at: datetime
    reason: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _validate_range(self) -> "BlockCreate":
        if self.starts_at.tzinfo is None or self.ends_at.tzinfo is None:
            raise ValueError("Informe data e hora com fuso horário")
        if self.ends_at <= self.starts_at:
            raise ValueError("O fim do bloqueio deve ser depois do início")
        return self


class BlockOut(OutputSchema):
    id: UUID
    starts_at: datetime
    ends_at: datetime
    reason: str | None = None
