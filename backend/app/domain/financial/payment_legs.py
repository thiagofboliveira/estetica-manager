"""Formas de pagamento de uma venda, vistas como "parcelas de pagamento" (RV-02).

PURO: sem SQLAlchemy, sem FastAPI. Quem monta a lista a partir da Sale é
`app/services/sale_legs.py`. Venda de uma forma só vira UMA perna com o valor todo; venda
dividida vira uma por forma. Caixa, recebíveis e dashboard iteram pernas e não precisam saber
qual dos dois casos é.

Invariante: Σ amount == gross_amount da venda e Σ fee_amount == fee_amount_applied.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class PaymentLeg:
    payment_method: str  # "PIX" | "DEBIT" | "CREDIT" | "CASH" | "TRANSFER"
    installments: int
    amount: Decimal
    fee_amount: Decimal
    expected_receipt_date: date | None
    # Crédito com antecipação automática ligada no ato da venda.
    anticipated: bool = False
