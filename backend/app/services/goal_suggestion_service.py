"""RN-04: sugere a meta do mês a partir dos 3 últimos meses fechados."""

from collections import defaultdict
from decimal import Decimal

from app.core.tz import today_in_timezone
from app.domain.financial.goal_suggestion import GoalSuggestion, suggest_monthly_goal
from app.domain.financial.period import last_n_closed_months_range
from app.repositories.professional import ProfessionalRepository
from app.repositories.sale import SaleRepository

GOAL_HISTORY_MONTHS = 3


class GoalSuggestionService:
    def __init__(self, sale_repo: SaleRepository, professional_repo: ProfessionalRepository) -> None:
        self._sales = sale_repo
        self._professionals = professional_repo

    def suggest(self) -> GoalSuggestion:
        professional = self._professionals.get_current()
        # I4: o "mês fechado" é o do fuso dela; sold_at já é o dia civil da venda nesse fuso.
        today = today_in_timezone(professional.timezone)
        date_from, date_to = last_n_closed_months_range(today, n=GOAL_HISTORY_MONTHS)

        by_month: dict[tuple[int, int], Decimal] = defaultdict(lambda: Decimal("0"))
        for sale in self._sales.list_in_period(date_from, date_to):  # só vendas ativas
            by_month[(sale.sold_at.year, sale.sold_at.month)] += sale.gross_amount
        return suggest_monthly_goal(list(by_month.values()))
