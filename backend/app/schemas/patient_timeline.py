from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.domain.patients.timeline import TimelineEventType
from app.schemas.types import MoneyOut


class TimelineEventOut(BaseModel):
    type: TimelineEventType
    occurred_at: datetime
    title: str
    detail: str | None = None
    amount: MoneyOut | None = None  # só SALE (I5); string no JSON (I1)
    status: str | None = None
    ref_id: UUID


class PatientTimelineOut(BaseModel):
    items: list[TimelineEventOut]
    limit: int
    offset: int
    has_more: bool
