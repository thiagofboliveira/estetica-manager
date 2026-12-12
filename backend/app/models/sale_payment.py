"""SalePayment — uma forma de pagamento de uma venda dividida (RV-02).

Só existe para venda paga em MAIS DE UMA forma (ex.: parte no Pix, parte no cartão). Venda de uma
forma só continua guardando tudo na própria `Sale` (payment_method, installments,
expected_receipt_date), sem linha aqui: não há reescrita nem backfill das vendas que já existem.

Dinheiro vive na Sale (I5): estas linhas só dizem COMO o valor dela foi pago. A soma de `amount`
é sempre igual a `sales.gross_amount`, e a soma de `fee_amount` a `sales.fee_amount_applied`.

Congelada no ato da venda (I3): valor, taxa aplicada e data prevista nunca mais mudam (ver
FROZEN_FIELDS). A taxa fica gravada aqui para a venda antiga não depender da regra de hoje.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantModel
from app.models.financial_settings import PaymentMethod


class SalePayment(TenantModel):
    __tablename__ = "sale_payments"
    __table_args__ = (
        # Mesma defesa de sale_items: nunca aponta para uma venda de outro tenant.
        ForeignKeyConstraint(
            ["sale_id", "professional_id"],
            ["sales.id", "sales.professional_id"],
            name="fk_sale_payments_sale",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("sale_id", "payment_method", name="uq_sale_payments_method"),
        CheckConstraint("amount > 0", name="ck_sale_payments_amount"),
        CheckConstraint("installments BETWEEN 1 AND 24", name="ck_sale_payments_installments"),
    )

    sale_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    # Ordem em que as formas foram informadas (0 = a primeira).
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    payment_method: Mapped[PaymentMethod] = mapped_column(
        Enum(PaymentMethod, name="payment_method", native_enum=False), nullable=False
    )
    installments: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2, asdecimal=True), nullable=False)

    # Snapshot da taxa desta transação (I3).
    fee_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2, asdecimal=True), nullable=False)
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2, asdecimal=True), nullable=False)
    # Crédito com antecipação automática ligada no ato da venda (D+2 em vez de D+30/parcela).
    anticipated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expected_receipt_date: Mapped[date | None] = mapped_column(Date, nullable=True)
