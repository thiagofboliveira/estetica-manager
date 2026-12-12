from datetime import datetime, time
from typing import Any
from uuid import UUID

from pydantic import field_validator

from app.domain.sales.session_state_machine import SessionStatus
from app.models.procedure import Modality
from app.schemas.base import InputSchema, OutputSchema
from app.schemas.types import MoneyOut


class SessionUpdate(InputSchema):
    scheduled_at: datetime | None = None
    status: SessionStatus | None = None
    cost_override: str | None = None
    notes: str | None = None

    @field_validator("status", "cost_override", "notes", mode="before")
    @classmethod
    def sanitize_optional_fields(cls, v: Any) -> Any:
        if isinstance(v, str) and not v.strip():
            return None
        return v


class SessionDetailOut(OutputSchema):
    id: UUID
    sale_item_id: UUID
    sequence_number: int
    scheduled_at: datetime | None
    completed_at: datetime | None
    confirmed_at: datetime | None = None
    status: SessionStatus
    modality: Modality
    cost_override: MoneyOut | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class AgendaItemOut(OutputSchema):
    id: UUID
    type: str = "SESSION"  # "SESSION" | "BOOKING"
    patient_id: UUID | None
    patient_name: str
    patient_phone: str | None = None
    procedure_id: UUID | None = None
    procedure_name: str
    scheduled_at: datetime
    modality: Modality
    status: str
    sequence_number: int | None = None
    total_sessions: int | None = None
    note: str | None = None
    confirmed_at: datetime | None = None
    professional_id: UUID | None = None
    professional_name: str | None = None
    # None = duração padrão da agenda (o procedimento não define a sua).
    duration_minutes: int | None = None
    # Alertas clínicos da anamnese (ex.: "Possui alergia?: Sim"), para ver antes de atender.
    risk_alerts: list[str] = []
    # A cliente já preencheu alguma ficha de anamnese (dela ou desta reserva).
    has_anamnesis: bool = False
    consent_whatsapp: bool = False
    # Mensagem de confirmação/lembrete com o link de confirmar num toque; só para atendimento
    # futuro e ainda ativo. O front abre o WhatsApp se houver consentimento, senão copia.
    confirmation_message: str | None = None


class UnconfirmedSessionOut(OutputSchema):
    session_id: UUID
    type: str = "SESSION"  # "SESSION" | "BOOKING"
    patient_name: str
    patient_phone: str | None
    procedure_name: str
    scheduled_at: datetime
    modality: Modality
    whatsapp_link: str | None
    consent_whatsapp: bool
    confirmed_at: datetime | None = None
    confirmed_via: str | None = None  # PV-01: PROFESSIONAL | PATIENT


class FreeSlotsOut(OutputSchema):
    slots: list[time]
    message: str


class OpenPackageOut(OutputSchema):
    sale_id: UUID
    sale_item_id: UUID
    patient_id: UUID
    patient_name: str
    patient_phone: str | None = None
    procedure_id: UUID
    procedure_name: str
    total_sessions: int
    used_sessions: int
    pending_sessions: int
    last_session_completed_at: datetime | None
    next_pending_session_id: UUID | None
