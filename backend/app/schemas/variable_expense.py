from datetime import date, datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.base import InputSchema, OutputSchema
from app.schemas.types import MoneyOut


class VariableExpenseCreate(InputSchema):
    spent_on: date
    amount: str = Field(description="Valor decimal, ex: '49.90'")
    label: str = Field(min_length=1, max_length=160)
    category: str | None = Field(default=None, max_length=80)

    @field_validator("amount", mode="before")
    @classmethod
    def _normalize_amount(cls, v: object) -> str:
        # Vírgula brasileira é aceita; float não (I1): o valor chega como texto.
        if isinstance(v, float):
            raise ValueError("Envie o valor como texto, ex: '49.90'")
        return str(v).strip().replace("R$", "").replace(" ", "").replace(",", ".")

    @field_validator("label", "category", mode="before")
    @classmethod
    def _trim_text(cls, v: object) -> object:
        return v.strip() or None if isinstance(v, str) else v


class VariableExpenseOut(OutputSchema):
    id: UUID
    spent_on: date
    amount: MoneyOut
    label: str
    category: str | None
    created_at: datetime


class VariableExpenseListOut(OutputSchema):
    month: str  # "2026-12"
    total: MoneyOut
    count: int
    items: list[VariableExpenseOut]
