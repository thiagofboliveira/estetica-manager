"""Schemas do assistente da página pública (BACKLOG_ASSISTENTE_HIBRIDO.md, fase 1)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.base import InputSchema, OutputSchema

# Origem do link (?origem=...). Lista fixa: texto livre aqui vira lixo no relatório.
AssistantOrigin = Literal["whatsapp", "instagram", "google", "site", "outro"]

# Eventos que o chat pode registrar. Lista fixa: rota pública não aceita nome livre.
AssistantEventName = Literal[
    "assistant_opened",
    "assistant_button_used",
    "assistant_handoff",
    "assistant_booking_clicked",
]


def _strip_required(v: object) -> object:
    return v.strip() if isinstance(v, str) else v


class FaqCreate(InputSchema):
    question: str = Field(min_length=3, max_length=200)
    answer: str = Field(min_length=1, max_length=1000)
    procedure_id: UUID | None = None
    position: int = Field(default=0, ge=0, le=999)
    is_active: bool = True

    _strip = field_validator("question", "answer", mode="before")(_strip_required)


class FaqUpdate(InputSchema):
    question: str | None = Field(default=None, min_length=3, max_length=200)
    answer: str | None = Field(default=None, min_length=1, max_length=1000)
    procedure_id: UUID | None = None
    position: int | None = Field(default=None, ge=0, le=999)
    is_active: bool | None = None

    _strip = field_validator("question", "answer", mode="before")(_strip_required)


class FaqOut(OutputSchema):
    id: UUID
    question: str
    answer: str
    procedure_id: UUID | None = None
    position: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AssistantQuestionOut(OutputSchema):
    id: UUID
    text: str
    origin: str | None = None
    created_at: datetime
    # O que a IA fez com a dúvida (DEC-08); None = IA desligada na época.
    status: str | None = None
    answer: str | None = None


class AssistantAiSettingsIn(InputSchema):
    """Super-admin: liga/desliga e teto da IA do assistente por clínica."""

    enabled: bool | None = None
    monthly_cap: int | None = Field(default=None, ge=0, le=100_000)


class AssistantAiSettingsOut(OutputSchema):
    clinic_id: UUID
    enabled: bool
    monthly_cap: int
    # Uso do mês corrente (fuso de Brasília), somando as profissionais da clínica.
    month_answered: int
    month_not_answered: int
    month_sensitive: int
    month_tokens_in: int
    month_tokens_out: int
    provider_configured: bool


class PublicQuestionIn(InputSchema):
    text: str = Field(min_length=3, max_length=500)
    origin: AssistantOrigin | None = None

    _strip = field_validator("text", mode="before")(_strip_required)


class PublicAiAnswerOut(OutputSchema):
    """Resposta da IA para a paciente (DEC-08). Texto puro; ações decididas pelo backend."""

    text: str
    procedure_id: UUID | None = None
    can_book: bool = True


class PublicQuestionOut(OutputSchema):
    ok: bool = True
    # None = a IA não respondeu (desligada, tema sensível, não sabia...): o chat
    # mostra "anotei e avisei a profissional", como na fase 1.
    answer: PublicAiAnswerOut | None = None


class PublicEventIn(InputSchema):
    name: AssistantEventName
    origin: AssistantOrigin | None = None
    # Qual botão ("precos", "cuidados"...) ou motivo do encaminhamento. Curto e opcional.
    detail: str | None = Field(default=None, max_length=40, pattern=r"^[a-z0-9_]+$")
    procedure_id: UUID | None = None
