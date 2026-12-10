"""Despesa avulsa do dia a dia (RV-06): compra de material, tráfego pago, transporte.

Diferente de FixedExpense (recorrente, mensal ou anual, entra no ponto de equilíbrio),
esta é um gasto pontual numa data. Entra no caixa do dia como "saída".
Não é apagada em silêncio: o registro é de dinheiro, então a exclusão é explícita.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantModel


class VariableExpense(TenantModel):
    __tablename__ = "variable_expenses"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_variable_expenses_amount"),
        Index("ix_variable_expenses_professional_spent", "professional_id", "spent_on"),
    )

    # DATE civil, não instante: "gastei R$ 50 na terça" não tem hora nem fuso (I4).
    spent_on: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2, asdecimal=True), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)


__all__ = ["VariableExpense"]
