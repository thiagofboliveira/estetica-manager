"""Despesas avulsas do dia a dia (RV-06)."""

import calendar
import re
from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentProfessional, DbSession
from app.core.money import ZERO, money
from app.core.tz import today_in_timezone
from app.models.variable_expense import VariableExpense
from app.repositories.professional import ProfessionalRepository
from app.repositories.variable_expense import VariableExpenseRepository
from app.schemas.variable_expense import (
    VariableExpenseCreate,
    VariableExpenseListOut,
    VariableExpenseOut,
)

MAX_AMOUNT = Decimal("10000000000")

router = APIRouter(prefix="/variable-expenses", tags=["variable-expenses"])


@router.get("", response_model=VariableExpenseListOut)
def list_variable_expenses(
    session: DbSession,
    professional_id: CurrentProfessional,
    month: str | None = Query(default=None, description="YYYY-MM; padrão: mês atual"),
) -> VariableExpenseListOut:
    if month is None:
        prof = ProfessionalRepository(session, professional_id).get_by_id(professional_id)
        today = today_in_timezone(prof.timezone if prof and prof.timezone else "America/Sao_Paulo")
        month = today.strftime("%Y-%m")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Mês inválido. Use AAAA-MM.")
    year, mon = int(month[:4]), int(month[5:])
    first, last = date(year, mon, 1), date(year, mon, calendar.monthrange(year, mon)[1])

    items = VariableExpenseRepository(session, professional_id).list_between(first, last)
    return VariableExpenseListOut(
        month=month,
        total=sum((i.amount for i in items), ZERO),
        count=len(items),
        items=[VariableExpenseOut.model_validate(i, from_attributes=True) for i in items],
    )


@router.post("", response_model=VariableExpenseOut, status_code=status.HTTP_201_CREATED)
def create_variable_expense(
    body: VariableExpenseCreate, session: DbSession, professional_id: CurrentProfessional
) -> VariableExpenseOut:
    try:
        amount = money(body.amount)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Valor inválido") from exc
    if amount <= 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "O valor deve ser maior que zero")
    if amount >= MAX_AMOUNT:
        # Numeric(12,2) comporta até 9.999.999.999,99; acima disso o banco dá erro 500.
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Valor alto demais")
    expense = VariableExpenseRepository(session, professional_id).add(
        VariableExpense(
            spent_on=body.spent_on, amount=amount, label=body.label, category=body.category
        )
    )
    session.flush()
    return VariableExpenseOut.model_validate(expense, from_attributes=True)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_variable_expense(
    expense_id: UUID, session: DbSession, professional_id: CurrentProfessional
) -> None:
    repo = VariableExpenseRepository(session, professional_id)
    expense = repo.get_by_id(expense_id)
    if expense is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Despesa não encontrada")
    session.delete(expense)
