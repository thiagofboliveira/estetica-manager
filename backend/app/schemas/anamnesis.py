"""Schemas para Anamnese Digital (AN-03)."""

import json
from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.models.anamnesis import QuestionFieldType
from app.schemas.base import InputSchema, OutputSchema


class AnamnesisQuestionCreate(InputSchema):
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(None, max_length=1000)
    field_type: str = Field(default=QuestionFieldType.YES_NO.value)
    options: list[str] | None = None
    is_required: bool = True
    is_risk_alert: bool = False
    risk_trigger_value: str | None = None
    order_index: int = 0

    @field_validator("field_type")
    @classmethod
    def validate_field_type(cls, v: str) -> str:
        valid_types = [t.value for t in QuestionFieldType]
        if v not in valid_types:
            raise ValueError(f"field_type deve ser um de {valid_types}")
        return v


class AnamnesisQuestionUpdate(InputSchema):
    title: str | None = Field(None, min_length=2, max_length=255)
    description: str | None = Field(None, max_length=1000)
    field_type: str | None = None
    options: list[str] | None = None
    is_required: bool | None = None
    is_risk_alert: bool | None = None
    risk_trigger_value: str | None = None
    order_index: int | None = None
    is_active: bool | None = None

    @field_validator("field_type")
    @classmethod
    def validate_field_type(cls, v: str | None) -> str | None:
        if v is None:
            return v
        valid_types = [t.value for t in QuestionFieldType]
        if v not in valid_types:
            raise ValueError(f"field_type deve ser um de {valid_types}")
        return v


class QuestionOrderUpdate(InputSchema):
    question_id: UUID
    order_index: int


class AnamnesisReorderQuestionsInput(InputSchema):
    questions: list[QuestionOrderUpdate]


class AnamnesisQuestionOut(OutputSchema):
    id: UUID
    template_id: UUID
    title: str
    description: str | None
    field_type: str
    options: list[str] | None
    is_required: bool
    is_risk_alert: bool
    risk_trigger_value: str | None
    order_index: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AnamnesisTemplateUpdate(InputSchema):
    title: str | None = Field(None, min_length=2, max_length=255)
    description: str | None = Field(None, max_length=1000)
    tcle_content: str | None = Field(None, max_length=10000)
    auto_request_on_booking: bool | None = None


class AnamnesisTemplateOut(OutputSchema):
    id: UUID
    title: str
    description: str | None
    tcle_content: str | None = None
    is_default: bool
    is_active: bool
    auto_request_on_booking: bool
    created_at: datetime
    updated_at: datetime
    questions: list[AnamnesisQuestionOut] = []


class PublicAnamnesisSubmitInput(InputSchema):
    patient_name: str = Field(..., min_length=2, max_length=255)
    patient_phone: str | None = Field(None, max_length=30)
    answers: dict[str, str | bool | list[str] | None] = Field(
        default_factory=dict, max_length=200
    )
    signature_name: str | None = Field(None, max_length=255)
    # ~300 KB de PNG em base64 sobra para uma assinatura desenhada; sem teto,
    # esta rota pública permitia gravar payloads arbitrários no banco.
    signature_image: str | None = Field(
        None,
        max_length=400_000,
        description="Assinatura desenhada no canvas em base64",
    )
    tcle_accepted: bool = Field(default=False, description="Ciência e aceite das orientações pós-procedimento")

    @field_validator("answers")
    @classmethod
    def _limit_answers_size(cls, v: dict) -> dict:
        # Endpoint público: sem teto, um payload gigante vai direto para o JSONB.
        if len(v) > 200 or len(json.dumps(v, ensure_ascii=False)) > 100_000:
            raise ValueError("Respostas excedem o tamanho permitido")
        for value in v.values():
            items = value if isinstance(value, list) else [value]
            for item in items:
                if isinstance(item, str) and len(item) > 5000:
                    raise ValueError("Resposta muito longa (máximo 5000 caracteres).")
        return v


class AnamnesisSubmissionOut(OutputSchema):
    id: UUID
    template_id: UUID
    patient_id: UUID | None
    booking_id: UUID | None
    public_token: str
    patient_name: str
    patient_phone: str | None
    answers: dict
    has_risk_alerts: bool
    risk_alerts_summary: list
    signature_name: str | None
    signature_image: str | None = None
    tcle_accepted: bool = False
    tcle_accepted_at: datetime | None = None
    client_ip: str | None = None
    patient_linked_via: str | None = None
    patient_linked_at: datetime | None = None
    submitted_at: datetime | None
    created_at: datetime


class SubmissionPatientLinkIn(InputSchema):
    """Vincular a ficha a uma cliente (ou `null` para desvincular)."""

    patient_id: UUID | None


class AnamnesisSubmissionListOut(OutputSchema):
    items: list[AnamnesisSubmissionOut]
    total_count: int
    page: int
    page_size: int


class PublicAnamnesisFormOut(OutputSchema):
    token: str
    clinic_name: str | None = None
    professional_name: str
    professional_slug: str | None = None
    template_title: str
    template_description: str | None = None
    tcle_content: str | None = None
    patient_name: str | None = None
    patient_phone: str | None = None
    is_submitted: bool = False
    submitted_at: datetime | None = None
    questions: list[AnamnesisQuestionOut]
