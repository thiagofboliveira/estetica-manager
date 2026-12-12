from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.core.money import ZERO, money
from app.models.financial_settings import FeePayer, PaymentMethod, SplitBase
from app.models.sale import SaleStatus, SaleType
from app.schemas.base import InputSchema, OutputSchema
from app.schemas.types import MoneyOut, RateOut


class SaleItemCreate(InputSchema):
    procedure_id: UUID
    quantity: int = Field(ge=1, le=100)


MAX_PAYMENT_PARTS = 4


class PaymentPartCreate(InputSchema):
    """Uma forma de pagamento de uma venda dividida (RV-02). `amount` em texto, como todo dinheiro (I1)."""

    payment_method: PaymentMethod
    installments: int = Field(default=1, ge=1, le=24)
    amount: str

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: str) -> str:
        try:
            m = money(v)
        except Exception as exc:
            raise ValueError(f"Valor inválido: {v}") from exc
        if m <= ZERO:
            raise ValueError("O valor de cada forma de pagamento precisa ser maior que zero")
        return str(m)

    @model_validator(mode="after")
    def _installments_only_on_credit(self) -> "PaymentPartCreate":
        if self.payment_method is not PaymentMethod.CREDIT and self.installments != 1:
            raise ValueError("Só o crédito pode ser parcelado")
        return self


class SaleCreate(InputSchema):
    patient_id: UUID
    type: SaleType
    items: list[SaleItemCreate] = Field(min_length=1)
    discount_amount: str = Field(default="0.00")
    # Pagamento de uma forma só. Com `payments` (venda dividida) fica de fora: a forma principal
    # da venda passa a ser a de maior valor.
    payment_method: PaymentMethod | None = None
    installments: int = Field(default=1, ge=1, le=24)
    # RV-02: duas ou mais formas (ex.: parte Pix, parte cartão). A soma tem que fechar com o valor
    # da venda depois do desconto; quem confere é o cálculo.
    payments: list[PaymentPartCreate] | None = Field(default=None, max_length=MAX_PAYMENT_PARTS)
    notes: str | None = None
    booking_id: UUID | None = None
    # Dia em que a venda aconteceu, se não foi hoje (esqueceu de lançar). Vazio = hoje, no fuso da profissional.
    sold_on: date | None = None

    @field_validator("booking_id", "notes", "sold_on", mode="before")
    @classmethod
    def sanitize_optional_fields(cls, v: Any) -> Any:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("discount_amount", mode="before")
    @classmethod
    def sanitize_discount_amount(cls, v: Any) -> Any:
        if v is None or (isinstance(v, str) and not v.strip()):
            return "0.00"
        return v

    @field_validator("discount_amount")
    @classmethod
    def validate_discount_amount(cls, v: str) -> str:
        try:
            m = money(v)
        except Exception as exc:
            raise ValueError(f"Valor de desconto inválido: {v}") from exc
        if m < ZERO:
            raise ValueError("Desconto não pode ser negativo")
        return str(m)

    @model_validator(mode="after")
    def _payment_form(self) -> "SaleCreate":
        if self.payments is None:
            if self.payment_method is None:
                raise ValueError("Informe a forma de pagamento")
            return self
        if self.payment_method is not None:
            raise ValueError("Envie a forma de pagamento OU a lista de formas, não as duas")
        if len(self.payments) < 2:
            raise ValueError("Pagamento dividido precisa de pelo menos duas formas")
        methods = [p.payment_method for p in self.payments]
        if len(set(methods)) != len(methods):
            raise ValueError("Cada forma de pagamento só pode aparecer uma vez")
        return self

    @model_validator(mode="after")
    def _pacote_pre_pago(self) -> "SaleCreate":
        # "PACKAGE significa pré-pago" (§11.2) — não há regra adicional
        # de validação aqui além da existente (venda sempre à vista no
        # sentido de "já paga"); type só direciona PENDING vs SCHEDULED
        # na geração de sessões.
        return self


class SaleItemOut(OutputSchema):
    id: UUID
    procedure_id: UUID
    quantity: int
    unit_price: MoneyOut
    unit_cost_estimated: MoneyOut
    return_interval_applied: int | None
    discount_allocated: MoneyOut


class SessionOut(OutputSchema):
    id: UUID
    sale_item_id: UUID
    sequence_number: int
    scheduled_at: datetime | None
    status: str
    modality: str


class SalePaymentOut(OutputSchema):
    """Como uma venda dividida foi paga (RV-02). Vazio na venda de uma forma só."""

    payment_method: PaymentMethod
    installments: int
    amount: MoneyOut
    fee_rate: RateOut
    fee_amount: MoneyOut
    expected_receipt_date: date | None


class SaleOut(OutputSchema):
    id: UUID
    patient_id: UUID
    type: SaleType
    sold_at: date
    status: SaleStatus

    payment_method: PaymentMethod
    installments: int

    items_total: MoneyOut
    discount_amount: MoneyOut
    gross_amount: MoneyOut

    split_applied: RateOut
    split_base_applied: SplitBase
    fee_payer_applied: FeePayer
    fee_applied: RateOut
    fee_amount_applied: MoneyOut

    cost_provisioned: MoneyOut
    cost_realized: MoneyOut

    net_profit: MoneyOut
    margin: RateOut | None
    expected_receipt_date: date | None

    notes: str | None
    created_at: datetime
    updated_at: datetime

    items: list[SaleItemOut] = Field(default_factory=list)
    sessions: list[SessionOut] = Field(default_factory=list)
    payments: list[SalePaymentOut] = Field(default_factory=list)


class SaleSimulationInput(InputSchema):
    procedure_id: UUID | None = None
    price: str | None = None
    estimated_cost: str | None = None
    payment_method: PaymentMethod = PaymentMethod.PIX
    installments: int = Field(default=1, ge=1, le=24)
    discount_amount: str = Field(default="0.00")
    # Só do simulador (RV-07): alíquota sobre o faturamento, ex. "6.00" = 6%. Vazio = sem imposto.
    tax_rate_percent: str | None = None

    @field_validator("tax_rate_percent", mode="before")
    @classmethod
    def sanitize_tax_rate(cls, v: Any) -> Any:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        if isinstance(v, float):
            raise ValueError("Envie a alíquota como texto, ex: '6.00'")
        text = str(v).strip().replace("%", "").replace(",", ".")
        try:
            rate = Decimal(text)
        except Exception as exc:
            raise ValueError(f"Alíquota inválida: {v}") from exc
        if rate < 0 or rate > 100:
            raise ValueError("A alíquota deve ficar entre 0 e 100")
        return str(rate)

    @field_validator("procedure_id", "price", "estimated_cost", mode="before")
    @classmethod
    def sanitize_optional_fields(cls, v: Any) -> Any:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("discount_amount", mode="before")
    @classmethod
    def sanitize_discount_amount(cls, v: Any) -> Any:
        if v is None or (isinstance(v, str) and not v.strip()):
            return "0.00"
        return v

    @field_validator("discount_amount")
    @classmethod
    def validate_discount_amount(cls, v: str) -> str:
        try:
            m = money(v)
        except Exception as exc:
            raise ValueError(f"Valor de desconto inválido: {v}") from exc
        if m < ZERO:
            raise ValueError("Desconto não pode ser negativo")
        return str(m)


class SaleSimulationOut(OutputSchema):
    price: MoneyOut
    estimated_cost: MoneyOut
    discount_amount: MoneyOut
    gross_amount: MoneyOut
    fee_rate: RateOut
    fee_amount: MoneyOut
    cost_provisioned: MoneyOut
    net_profit: MoneyOut
    margin: RateOut | None
    is_negative_margin: bool
    negative_margin_alert: str | None = None
    # ESTIMATIVAS do simulador (RV-07): nunca entram no lucro real de uma venda (congelado, I3).
    tax_amount: MoneyOut | None = None
    hour_cost: MoneyOut | None = None  # despesas fixas do mês ÷ horas de expediente do mês
    duration_minutes: int | None = None
    duration_is_default: bool = False  # True: o procedimento não tem duração, usamos a padrão
    time_cost: MoneyOut | None = None
    profit_after_estimates: MoneyOut | None = None
    # Por que não há custo da hora (ex.: expediente não definido). Nunca um número inventado.
    estimates_note: str | None = None

