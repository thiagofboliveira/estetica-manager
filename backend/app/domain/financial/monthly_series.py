"""Série mensal de faturamento e lucro líquido (aba financeira dos Relatórios).

PURO: sem SQLAlchemy, sem FastAPI (backend/ENGENHARIA.md §5).

Agrupa pela data civil da venda (`sold_at`, já no fuso da profissional —
I4) e soma em Decimal (I1). A série é CONTÍNUA: mês sem venda aparece com
zero, para o gráfico não "pular" meses. Vendas canceladas/estornadas são
filtradas por quem monta a entrada (repository só traz ACTIVE).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.core.money import ZERO, money


@dataclass(frozen=True)
class MonthlySaleInput:
    sold_at: date
    gross_amount: Decimal
    net_profit: Decimal


@dataclass(frozen=True)
class MonthlyPoint:
    year_month: str  # "YYYY-MM"
    gross_revenue: Decimal
    net_profit: Decimal
    sale_count: int


def month_range(today: date, months: int) -> list[str]:
    """Os `months` meses terminando no mês de `today`, do mais antigo ao atual."""
    index = today.year * 12 + (today.month - 1)
    result: list[str] = []
    for i in range(index - months + 1, index + 1):
        result.append(f"{i // 12:04d}-{i % 12 + 1:02d}")
    return result


def build_monthly_series(
    sales: Iterable[MonthlySaleInput], *, today: date, months: int
) -> list[MonthlyPoint]:
    labels = month_range(today, months)
    gross = {label: ZERO for label in labels}
    net = {label: ZERO for label in labels}
    count = {label: 0 for label in labels}
    for sale in sales:
        label = f"{sale.sold_at.year:04d}-{sale.sold_at.month:02d}"
        if label not in gross:
            continue  # fora da janela
        gross[label] += sale.gross_amount
        net[label] += sale.net_profit
        count[label] += 1
    return [
        MonthlyPoint(
            year_month=label,
            gross_revenue=money(gross[label]),
            net_profit=money(net[label]),
            sale_count=count[label],
        )
        for label in labels
    ]
