import re
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.procedure import Modality, ProcedureType, SessionPlan
from app.schemas.base import InputSchema, OutputSchema
from app.schemas.types import MoneyOut

# Foto enviada pela plataforma: o navegador comprime para ~50-150 KB; 700 mil caracteres
# de base64 (~500 KB) é folga, não meta. Ela volta em toda listagem de procedimentos.
MAX_UPLOADED_IMAGE_CHARS = 700_000
MAX_IMAGE_LINK_CHARS = 500
_UPLOADED_IMAGE = re.compile(r"^data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$")


def _clean_image_url(v: object) -> str | None:
    """Link http(s) de até 500 caracteres, ou foto enviada (data URL JPEG/PNG/WebP)."""
    if not v or not str(v).strip():
        return None
    s = str(v).strip()
    if s.startswith("data:"):
        if len(s) > MAX_UPLOADED_IMAGE_CHARS:
            raise ValueError("A foto ficou grande demais. Tente outra imagem.")
        if not _UPLOADED_IMAGE.match(s):
            raise ValueError("Envie uma foto em JPG, PNG ou WebP.")
        return s
    if len(s) > MAX_IMAGE_LINK_CHARS:
        raise ValueError("URL da foto deve ter no máximo 500 caracteres")
    return s


class ProcedureSupplyItem(BaseModel):
    supply_id: UUID
    quantity: Decimal = Field(default=Decimal("1.00"), ge=0)
    supply_name: str | None = None
    unit_measure: str | None = None
    cost_price: str | None = None
    subtotal_cost: str | None = None

    @field_validator("cost_price", "subtotal_cost", mode="before")
    @classmethod
    def _sanitize_money_fields(cls, v: object) -> str | None:
        if v is None or v == "":
            return None
        if isinstance(v, (int, float, Decimal)):
            return f"{Decimal(str(v)):.2f}"
        return str(v).strip()

    @field_validator("quantity", mode="before")
    @classmethod
    def _sanitize_qty(cls, v: object) -> Decimal:
        if v is None or v == "":
            return Decimal("1.00")
        return Decimal(str(v))


class ProcedureCreate(InputSchema):
    name: str = Field(min_length=1, max_length=120)
    type: ProcedureType = ProcedureType.SERVICE
    price: str = Field(description="Valor decimal, ex: '150.00'")
    estimated_cost: str = Field(description="Valor decimal, ex: '40.00'")
    return_interval_days: int | None = Field(default=None, ge=0)
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    default_modality: Modality = Modality.IN_PERSON
    split_override: str | None = Field(
        default=None,
        description="Percentual de comissão customizado, ex: '30.00' (E6 / P1)",
    )
    is_invasive: bool = False
    session_plan: SessionPlan = SessionPlan.SINGLE
    image_url: str | None = Field(default=None, max_length=MAX_UPLOADED_IMAGE_CHARS)
    supplies: list[ProcedureSupplyItem] | None = None
    # Conteúdo que o assistente da página pública mostra (AST-C1). "" ou espaços = apaga.
    description: str | None = Field(default=None, max_length=500)
    preparation: str | None = Field(default=None, max_length=1500)
    aftercare: str | None = Field(default=None, max_length=1500)

    @field_validator("return_interval_days", mode="before")
    @classmethod
    def _sanitize_return_interval(cls, v: object) -> int | None:
        if v is None or v == "":
            return None
        try:
            val = int(v)
            return val if val >= 0 else None
        except (ValueError, TypeError):
            return None

    @field_validator("image_url", mode="before")
    @classmethod
    def _sanitize_image_url(cls, v: object) -> str | None:
        return _clean_image_url(v)

    @field_validator("description", "preparation", "aftercare", mode="before")
    @classmethod
    def _clean_content(cls, v: object) -> str | None:
        if v is None:
            return None
        text = str(v).strip()
        return text or None

    @field_validator("price", "estimated_cost", "split_override", mode="before")
    @classmethod
    def _sanitize_money_strings(cls, v: object) -> str | None:
        if v is None or v == "":
            return None
        return str(v).strip().replace("R$", "").replace(" ", "").replace(",", ".")

    @model_validator(mode="after")
    def _produto_sem_intervalo_de_retorno(self) -> "ProcedureCreate":
        # Produto revendido não tem janela de retorno clínico (MVP v6 §9).
        if self.type is ProcedureType.PRODUCT:
            self.return_interval_days = None
        return self


class ProcedureUpdate(InputSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    type: ProcedureType | None = None
    price: str | None = None
    estimated_cost: str | None = None
    return_interval_days: int | None = Field(default=None, ge=0)
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    default_modality: Modality | None = None
    split_override: str | None = None
    is_active: bool | None = None
    is_invasive: bool | None = None
    session_plan: SessionPlan | None = None
    image_url: str | None = Field(default=None, max_length=MAX_UPLOADED_IMAGE_CHARS)
    supplies: list[ProcedureSupplyItem] | None = None
    # Conteúdo que o assistente da página pública mostra (AST-C1). "" ou espaços = apaga.
    description: str | None = Field(default=None, max_length=500)
    preparation: str | None = Field(default=None, max_length=1500)
    aftercare: str | None = Field(default=None, max_length=1500)

    @field_validator("return_interval_days", mode="before")
    @classmethod
    def _sanitize_return_interval(cls, v: object) -> int | None:
        if v is None or v == "":
            return None
        try:
            val = int(v)
            return val if val >= 0 else None
        except (ValueError, TypeError):
            return None

    @field_validator("image_url", mode="before")
    @classmethod
    def _sanitize_image_url(cls, v: object) -> str | None:
        return _clean_image_url(v)

    @field_validator("description", "preparation", "aftercare", mode="before")
    @classmethod
    def _clean_content(cls, v: object) -> str | None:
        if v is None:
            return None
        text = str(v).strip()
        return text or None

    @field_validator("price", "estimated_cost", "split_override", mode="before")
    @classmethod
    def _sanitize_money_strings(cls, v: object) -> str | None:
        if v is None or v == "":
            return None
        return str(v).strip().replace("R$", "").replace(" ", "").replace(",", ".")

    @model_validator(mode="after")
    def _produto_sem_intervalo_de_retorno(self) -> "ProcedureUpdate":
        if self.type is ProcedureType.PRODUCT:
            self.return_interval_days = None
        return self


class ProcedureOut(OutputSchema):
    id: UUID
    name: str
    type: ProcedureType
    price: MoneyOut
    estimated_cost: MoneyOut
    return_interval_days: int | None
    duration_minutes: int | None = None
    default_modality: Modality
    split_override: MoneyOut | None = None
    is_active: bool
    is_invasive: bool
    session_plan: SessionPlan
    image_url: str | None = None
    description: str | None = None
    preparation: str | None = None
    aftercare: str | None = None
    supplies: list[ProcedureSupplyItem] = []
    created_at: datetime
    updated_at: datetime


class ProcedureListOut(OutputSchema):
    items: list[ProcedureOut]
    total_count: int
    page: int
    page_size: int


class ProcedureTemplateOut(OutputSchema):
    template_id: str
    name: str
    type: str = "SERVICE"
    suggested_price: MoneyOut
    suggested_cost: MoneyOut
    suggested_return_interval_days: int | None
    category: str
    is_suggested: bool = True


class ProcedureFromTemplateCreate(InputSchema):
    template_id: str = Field(description="Identificador do template (slug)")
    name: str | None = Field(default=None, description="Nome customizado (opcional)")
    price: str | None = Field(default=None, description="Preço customizado (opcional)")
    estimated_cost: str | None = Field(
        default=None, description="Custo customizado (opcional)"
    )
    return_interval_days: int | None = Field(
        default=None, ge=0, description="Intervalo de retorno customizado (opcional)"
    )
    default_modality: Modality = Modality.IN_PERSON
    split_override: str | None = Field(
        default=None, description="Percentual de comissão customizado (opcional)"
    )
    image_url: str | None = Field(
        default=None, description="URL da foto customizada do procedimento (opcional)"
    )
