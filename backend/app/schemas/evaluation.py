"""Schemas da ficha de avaliação (EV-01)."""

from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.models.evaluation import EvaluationFieldType
from app.schemas.base import InputSchema, OutputSchema

_CHOICE_TYPES = {EvaluationFieldType.SELECT.value, EvaluationFieldType.MULTI_SELECT.value}
_VALID_TYPES = [t.value for t in EvaluationFieldType]


class EvaluationQuestionCreate(InputSchema):
    section: str = Field(..., min_length=2, max_length=120)
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(None, max_length=1000)
    field_type: str = Field(default=EvaluationFieldType.TEXT.value)
    options: list[str] | None = None
    is_required: bool = False
    order_index: int = 0

    @field_validator("field_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        if v not in _VALID_TYPES:
            raise ValueError(f"field_type deve ser um de {_VALID_TYPES}")
        return v

    @model_validator(mode="after")
    def _options_match_type(self) -> "EvaluationQuestionCreate":
        if self.field_type in _CHOICE_TYPES:
            opts = [o.strip() for o in (self.options or []) if o and o.strip()]
            if len(opts) < 2:
                raise ValueError("Informe ao menos duas opções")
            self.options = opts
        else:
            self.options = None
        return self


class EvaluationQuestionUpdate(InputSchema):
    section: str | None = Field(None, min_length=2, max_length=120)
    title: str | None = Field(None, min_length=2, max_length=255)
    description: str | None = Field(None, max_length=1000)
    field_type: str | None = None
    options: list[str] | None = None
    is_required: bool | None = None
    order_index: int | None = None
    is_active: bool | None = None

    @field_validator("field_type")
    @classmethod
    def _valid_type(cls, v: str | None) -> str | None:
        if v is not None and v not in _VALID_TYPES:
            raise ValueError(f"field_type deve ser um de {_VALID_TYPES}")
        return v


class EvaluationReorderItem(InputSchema):
    id: UUID
    order_index: int


class EvaluationReorderInput(InputSchema):
    items: list[EvaluationReorderItem] = Field(..., min_length=1, max_length=200)


class EvaluationQuestionOut(OutputSchema):
    id: UUID
    section: str
    title: str
    description: str | None
    field_type: str
    options: list[str] | None
    is_required: bool
    order_index: int
    is_active: bool


class EvaluationFormOut(OutputSchema):
    questions: list[EvaluationQuestionOut]


# value: texto, "yes"/"no", opção escolhida ou lista de opções (multi_select).
AnswerValue = str | list[str]


class EvaluationCreate(InputSchema):
    patient_id: UUID
    evaluated_at: datetime | None = None
    answers: dict[UUID, AnswerValue] = Field(default_factory=dict)


class EvaluationUpdate(InputSchema):
    evaluated_at: datetime | None = None
    answers: dict[UUID, AnswerValue] | None = None


class EvaluationAnswerOut(OutputSchema):
    question_id: UUID
    section: str
    title: str
    field_type: str
    value: AnswerValue


class EvaluationOut(OutputSchema):
    id: UUID
    patient_id: UUID
    evaluated_at: datetime
    answers: list[EvaluationAnswerOut]
    created_at: datetime
