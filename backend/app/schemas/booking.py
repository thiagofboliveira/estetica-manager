from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import Field

from app.domain.bookings.enums import BookingStatus
from app.models.procedure import Modality
from app.schemas.base import InputSchema, OutputSchema


class BookingCreate(InputSchema):
    patient_id: UUID | None = None
    patient_name_hint: str | None = None
    patient_phone: str | None = None
    procedure_id: UUID | None = None
    scheduled_at: datetime
    modality: Modality = Modality.IN_PERSON
    note: str | None = None
    # A-02: só a origem pública informa isto — o agendamento feito pela
    # própria profissional não implica consentimento da paciente.
    patient_consent_whatsapp: bool = False


class BookingUpdate(InputSchema):
    patient_id: UUID | None = None
    patient_name_hint: str | None = None
    patient_phone: str | None = None
    procedure_id: UUID | None = None
    scheduled_at: datetime | None = None
    modality: Modality | None = None
    note: str | None = None
    status: BookingStatus | None = None


class BookingOut(OutputSchema):
    id: UUID
    patient_id: UUID | None
    patient_name: str | None = None
    patient_name_hint: str | None = None
    patient_phone: str | None = None
    procedure_id: UUID | None = None
    procedure_name: str | None = None
    scheduled_at: datetime
    modality: Modality
    note: str | None
    status: BookingStatus
    management_token: str
    sale_id: UUID | None
    confirmed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PublicBookingCreate(InputSchema):
    procedure_id: UUID
    scheduled_at: datetime
    patient_name: str = Field(min_length=2, max_length=120)
    patient_phone: str = Field(min_length=8, max_length=30)
    note: str | None = Field(default=None, max_length=500)
    # A-02: opt-in explícito, default False. O agendamento funciona sem
    # marcar — só o lembrete por WhatsApp fica indisponível (I6/opportunity_rules).
    patient_consent_whatsapp: bool = False


class PublicBookingReschedule(InputSchema):
    scheduled_at: datetime | None = None
    procedure_id: UUID | None = None
    note: str | None = None


class PublicProcedureOut(OutputSchema):
    id: UUID
    name: str
    price: Decimal
    return_interval_days: int | None = None
    duration_minutes: int | None = None
    session_plan: str
    image_url: str | None = None
    description: str | None = None
    preparation: str | None = None
    aftercare: str | None = None


class PublicFaqOut(OutputSchema):
    id: UUID
    question: str
    answer: str
    # NULL = dúvida geral da clínica.
    procedure_id: UUID | None = None


class PublicProfessionalInfo(OutputSchema):
    name: str
    slug: str
    bio: str | None = None
    avatar_url: str | None = None
    specialty: str | None = None
    practicing_since: int | None = None
    credentials: str | None = None
    service_area: str | None = None
    reviews_url: str | None = None
    instagram_handle: str | None = None
    address: str | None = None
    # Texto livre da profissional; a página mostra antes da paciente confirmar.
    cancellation_policy: str | None = None
    payment_methods: str | None = None
    # WhatsApp da profissional, só dígitos, para o "Falar com a profissional" do chat.
    whatsapp: str | None = None
    clinic_name: str | None = None
    procedures: list[PublicProcedureOut]
    faqs: list[PublicFaqOut] = []
    # False enquanto a profissional não salvou o horário: a página mostra o perfil,
    # mas não oferece horários nem aceita reserva.
    booking_open: bool = True


class PublicBookingOut(OutputSchema):
    id: UUID
    professional_name: str
    professional_slug: str | None = None
    patient_name: str
    patient_phone: str | None = None
    procedure_id: UUID | None = None
    procedure_name: str | None = None
    procedure_price: Decimal | None = None
    # None = a clínica usa o horário padrão da agenda (o procedimento não define a duração).
    duration_minutes: int | None = None
    scheduled_at: datetime
    status: BookingStatus
    note: str | None = None
    management_token: str
