"""RN-04: meta do mês sugerida pelo histórico (média dos meses fechados + 10%).

Cálculo puro: recebe o faturamento bruto de cada mês fechado e devolve a sugestão.
Só entram meses com venda: quem começou a usar há 1 mês não teria a média puxada
para baixo por dois meses vazios que não representam o salão.
"""

from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal

from app.core.money import money

GOAL_GROWTH = Decimal("1.10")
GOAL_ROUNDING_STEP = Decimal("100")


@dataclass(frozen=True)
class GoalSuggestion:
    suggested_goal: Decimal | None
    average_revenue: Decimal | None
    months_used: int


def suggest_monthly_goal(monthly_revenues: list[Decimal]) -> GoalSuggestion:
    """Média dos meses com faturamento > 0, mais 10%, arredondada para cima em R$ 100."""
    with_sales = [money(v) for v in monthly_revenues if money(v) > 0]
    if not with_sales:
        return GoalSuggestion(suggested_goal=None, average_revenue=None, months_used=0)

    average = money(sum(with_sales, Decimal("0")) / len(with_sales))
    target = average * GOAL_GROWTH
    rounded = (target / GOAL_ROUNDING_STEP).to_integral_value(rounding=ROUND_CEILING) * GOAL_ROUNDING_STEP
    return GoalSuggestion(
        suggested_goal=money(rounded),
        average_revenue=average,
        months_used=len(with_sales),
    )
