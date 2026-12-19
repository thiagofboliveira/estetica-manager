"""Schemas Pydantic para Billing, Planos e Assinaturas."""

from datetime import datetime

from pydantic import Field, field_validator

from app.domain.billing.pricing import BillingCycle
from app.schemas.base import InputSchema, OutputSchema


class PlanCycleOut(OutputSchema):
    cycle: BillingCycle
    months: int
    monthly_equivalent: str
    total_amount: str
    savings_percentage: str
    badge: str | None = None
    is_featured: bool = False


class PlanOut(OutputSchema):
    id: str
    name: str
    description: str
    trial_days: int
    is_launch_promo: bool
    promo_headline: str
    promo_badge: str
    features: list[str]
    cycles: list[PlanCycleOut]


class CouponValidateIn(InputSchema):
    code: str = Field(min_length=2, max_length=50)
    cycle: BillingCycle

    @field_validator("cycle", mode="before")
    @classmethod
    def normalize_cycle(cls, v: object) -> object:
        if isinstance(v, str):
            return v.upper()
        return v


class CouponValidateOut(OutputSchema):
    is_valid: bool
    code: str
    discount_type: str | None = None
    original_amount: str
    discount_amount: str
    final_amount: str
    savings_percentage: str
    # Por quantas cobranças o desconto vale (None = para sempre; 1 = só a primeira).
    duration_charges: int | None = None
    message: str | None = None


class CheckoutIn(InputSchema):
    cycle: BillingCycle
    coupon_code: str | None = Field(default=None, max_length=50)
    billing_type: str = Field(default="UNDEFINED", description="UNDEFINED, PIX, CREDIT_CARD, BOLETO")
    document: str | None = Field(default=None, max_length=20, description="CPF ou CNPJ para emissão de nota")
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("cycle", mode="before")
    @classmethod
    def normalize_cycle(cls, v: object) -> object:
        if isinstance(v, str):
            return v.upper()
        return v


class CheckoutOut(OutputSchema):
    subscription_id: str
    status: str
    amount: str
    cycle: BillingCycle
    invoice_url: str | None = None
    pix_qrcode_payload: str | None = None
    first_due_date: str
    is_trial_included: bool


class SubscriptionStatusOut(OutputSchema):
    status: str
    plan_id: str
    cycle: BillingCycle
    amount: str
    trial_started_at: datetime
    trial_ends_at: datetime
    days_left_in_trial: int
    is_trial_active: bool
    is_subscription_active: bool
    # Passe livre do Super Admin: usa sem assinatura paga e sem aviso de teste vencido.
    is_free_pass: bool = False
    # Código do estado exibido, o mesmo das telas do Super Admin
    # (TRIAL, TRIAL_EXPIRED, ACTIVE, PAST_DUE, CANCELED, FREE_PASS, NONE).
    display_status: str = "NONE"
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    # Só quando a renovação não foi paga (PAST_DUE): até quando o acesso segue.
    access_until: datetime | None = None
    invoice_url: str | None = None
