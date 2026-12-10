from datetime import date
from uuid import UUID

from app.models.variable_expense import VariableExpense
from app.repositories.base import TenantRepository


class VariableExpenseRepository(TenantRepository[VariableExpense]):
    model = VariableExpense

    def list_between(self, first: date, last: date) -> list[VariableExpense]:
        """Despesas com spent_on em [first, last], inclusive. Mais recentes primeiro."""
        stmt = (
            self._scoped()
            .where(VariableExpense.spent_on >= first, VariableExpense.spent_on <= last)
            .order_by(VariableExpense.spent_on.desc(), VariableExpense.created_at.desc())
        )
        return list(self._session.scalars(stmt))

    def get_by_id(self, expense_id: UUID) -> VariableExpense | None:
        return self._session.scalar(self._scoped().where(VariableExpense.id == expense_id))
