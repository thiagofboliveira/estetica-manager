"""Estimativas do simulador de preço: imposto e custo do tempo (RV-07).

PURO: sem SQLAlchemy, sem FastAPI, sem I/O. NUNCA entra no cálculo da venda real: o lucro
de uma venda é congelado (I3) e não leva imposto nem custo do tempo. São contas à parte,
só no simulador, e sempre rotuladas como estimativa (I7).

Custo do tempo = despesas fixas do mês ÷ horas de expediente do mês. É o custo de cada hora
DISPONÍVEL: se a agenda não enche, o custo da hora realmente trabalhada é maior.
"""

from dataclasses import dataclass
from datetime import time
from decimal import Decimal

from app.core.money import ZERO, money

WEEKS_PER_YEAR = Decimal(52)
MONTHS_PER_YEAR = Decimal(12)


@dataclass(frozen=True)
class WorkDayHours:
    is_open: bool
    start: time
    end: time
    break_start: time | None = None
    break_end: time | None = None


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def weekly_work_minutes(days: list[WorkDayHours]) -> int:
    """Minutos de atendimento por semana: expediente menos o almoço, só dos dias abertos."""
    total = 0
    for d in days:
        if not d.is_open:
            continue
        worked = _minutes(d.end) - _minutes(d.start)
        if d.break_start is not None and d.break_end is not None:
            worked -= _minutes(d.break_end) - _minutes(d.break_start)
        total += max(worked, 0)
    return total


def monthly_work_hours(days: list[WorkDayHours]) -> Decimal | None:
    """Horas de expediente por mês (52 semanas ÷ 12). None se não há expediente."""
    minutes = weekly_work_minutes(days)
    if minutes <= 0:
        return None
    return Decimal(minutes) / Decimal(60) * WEEKS_PER_YEAR / MONTHS_PER_YEAR


def hour_cost(monthly_fixed: Decimal, monthly_hours: Decimal | None) -> Decimal | None:
    """Quanto custa, em despesas fixas, cada hora de expediente. None sem expediente definido."""
    if monthly_hours is None or monthly_hours <= 0:
        return None
    return money(monthly_fixed / monthly_hours)


def time_cost(cost_per_hour: Decimal, duration_minutes: int) -> Decimal:
    """Parte das despesas fixas que o tempo deste atendimento consome."""
    return money(cost_per_hour * Decimal(duration_minutes) / Decimal(60))


def tax_amount(gross: Decimal, rate_percent: Decimal) -> Decimal:
    """Imposto sobre o faturamento (ex.: Simples Nacional, "6.00" = 6%). MEI paga valor fixo
    por mês: isso entra em Despesas Fixas, não aqui."""
    if rate_percent < 0:
        raise ValueError("A alíquota não pode ser negativa")
    return money(gross * rate_percent / Decimal(100))


@dataclass(frozen=True)
class PriceEstimates:
    tax_amount: Decimal | None
    hour_cost: Decimal | None
    duration_minutes: int
    duration_is_default: bool
    time_cost: Decimal | None
    profit_after_estimates: Decimal | None


def estimate(
    *,
    gross: Decimal,
    net_profit: Decimal,
    tax_rate_percent: Decimal | None,
    monthly_fixed: Decimal,
    days: list[WorkDayHours],
    duration_minutes: int | None,
    default_duration_minutes: int,
) -> PriceEstimates:
    """Lucro da simulação depois do imposto e do custo do tempo (estimado)."""
    tax = tax_amount(gross, tax_rate_percent) if tax_rate_percent is not None else None
    cost_per_hour = hour_cost(monthly_fixed, monthly_work_hours(days))
    duration = duration_minutes or default_duration_minutes
    tcost = time_cost(cost_per_hour, duration) if cost_per_hour is not None else None

    after = net_profit - (tax or ZERO) - (tcost or ZERO)
    has_estimate = tax is not None or tcost is not None
    return PriceEstimates(
        tax_amount=tax,
        hour_cost=cost_per_hour,
        duration_minutes=duration,
        duration_is_default=duration_minutes is None,
        time_cost=tcost,
        profit_after_estimates=money(after) if has_estimate else None,
    )
