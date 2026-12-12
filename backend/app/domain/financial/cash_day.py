"""Caixa do dia (RV-05).

PURO: sem SQLAlchemy, sem FastAPI, sem I/O. Soma, por forma de pagamento, o que a
profissional vendeu num dia e separa o que entra no mesmo dia do que fica a receber.

Previsão, não conciliação (I7): "entra no dia" segue a regra do cálculo de venda
(Pix, débito, dinheiro e transferência: D+0; crédito: parcelas a prazo). O sistema não
lê o extrato do banco, então isto é o que DEVE ter entrado, não o que entrou.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.core.money import ZERO

# Mesma regra de expected_receipt_date (calculator.py): só o crédito não cai no dia.
CASH_ON_THE_DAY = frozenset({"PIX", "DEBIT", "CASH", "TRANSFER"})
METHOD_ORDER = ("PIX", "DEBIT", "CASH", "TRANSFER", "CREDIT")


@dataclass(frozen=True)
class DaySale:
    """Uma forma de pagamento de uma venda do dia (RV-02). Venda de uma forma só é uma linha; venda
    dividida são várias, uma por forma, com o valor e a taxa DA FORMA. `is_primary` marca uma linha
    por venda: só ela conta como "venda" e leva o lucro, para não contar a mesma venda duas vezes."""

    payment_method: str
    status: str  # ACTIVE | CANCELLED | REFUNDED
    gross_amount: Decimal  # valor pago por ESTA forma
    fee_amount: Decimal  # taxa desta transação
    net_profit: Decimal  # lucro da venda inteira na linha primária; zero nas demais
    is_primary: bool = True


@dataclass(frozen=True)
class MethodTotals:
    payment_method: str
    count: int
    gross: Decimal
    fee: Decimal
    net: Decimal  # gross - fee: o que a profissional recebe
    on_the_day: bool


@dataclass(frozen=True)
class CashDaySummary:
    sales_count: int
    by_method: list[MethodTotals]
    gross_total: Decimal
    fee_total: Decimal
    net_total: Decimal
    received_on_the_day: Decimal  # líquido do que cai no próprio dia
    to_receive: Decimal  # líquido do crédito (a prazo)
    net_profit_total: Decimal  # lucro realizado das vendas ativas (vem pronto da venda)
    voided_count: int
    voided_gross: Decimal  # canceladas/estornadas: fora de todos os totais acima
    expenses_total: Decimal  # despesas avulsas lançadas para o dia (RV-06)
    expenses_count: int
    # Previsão (I7): o que entra no dia menos o que saiu. Não é saldo bancário.
    expected_balance: Decimal


def summarize_day(sales: list[DaySale], expenses: list[Decimal] | None = None) -> CashDaySummary:
    spent = expenses or []
    active = [s for s in sales if s.status == "ACTIVE"]
    voided = [s for s in sales if s.status != "ACTIVE"]
    active_sales = [s for s in active if s.is_primary]
    voided_sales = [s for s in voided if s.is_primary]

    by_method: list[MethodTotals] = []
    for method in METHOD_ORDER:
        group = [s for s in active if s.payment_method == method]
        if not group:
            continue
        gross = sum((s.gross_amount for s in group), ZERO)
        fee = sum((s.fee_amount for s in group), ZERO)
        by_method.append(
            MethodTotals(
                payment_method=method,
                count=len(group),  # vendas pagas nesta forma (uma venda dividida entra em cada forma dela)
                gross=gross,
                fee=fee,
                net=gross - fee,
                on_the_day=method in CASH_ON_THE_DAY,
            )
        )

    received = sum((m.net for m in by_method if m.on_the_day), ZERO)
    expenses_total = sum(spent, ZERO)

    return CashDaySummary(
        sales_count=len(active_sales),
        by_method=by_method,
        gross_total=sum((m.gross for m in by_method), ZERO),
        fee_total=sum((m.fee for m in by_method), ZERO),
        net_total=sum((m.net for m in by_method), ZERO),
        received_on_the_day=received,
        to_receive=sum((m.net for m in by_method if not m.on_the_day), ZERO),
        net_profit_total=sum((s.net_profit for s in active), ZERO),
        voided_count=len(voided_sales),
        voided_gross=sum((s.gross_amount for s in voided), ZERO),
        expenses_total=expenses_total,
        expenses_count=len(spent),
        expected_balance=received - expenses_total,
    )
