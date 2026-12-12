"""Caixa do dia (RV-05)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentProfessional, DbSession
from app.core.money import ZERO
from app.core.tz import today_in_timezone
from app.domain.financial.cash_day import DaySale, summarize_day
from app.repositories.professional import ProfessionalRepository
from app.repositories.sale import SaleRepository
from app.repositories.variable_expense import VariableExpenseRepository
from app.schemas.cash import CashDayOut, MethodTotalsOut
from app.services.sale_legs import payment_legs

router = APIRouter(prefix="/cash", tags=["cash"])


def _repos(session: DbSession, professional_id: CurrentProfessional):
    return (
        SaleRepository(session, professional_id),
        ProfessionalRepository(session, professional_id),
        VariableExpenseRepository(session, professional_id),
    )


Repos = Annotated[tuple, Depends(_repos)]


@router.get("/day", response_model=CashDayOut)
def get_cash_day(
    repos: Repos,
    day: date | None = Query(default=None, alias="date"),
) -> CashDayOut:
    """Vendas do dia por forma de pagamento. Sem `date`, usa "hoje" no fuso da profissional (I4)."""
    sales_repo, prof_repo, expenses_repo = repos
    if day is None:
        prof = prof_repo.get_current()
        day = today_in_timezone(prof.timezone if prof and prof.timezone else "America/Sao_Paulo")

    summary = summarize_day(
        [
            DaySale(
                payment_method=leg.payment_method,
                status=s.status.value,
                gross_amount=leg.amount,
                fee_amount=leg.fee_amount,
                net_profit=s.net_profit if index == 0 else ZERO,
                is_primary=index == 0,
            )
            for s in sales_repo.list_sold_on(day)
            for index, leg in enumerate(payment_legs(s))
        ],
        [e.amount for e in expenses_repo.list_between(day, day)],
    )
    return CashDayOut(
        date=day,
        sales_count=summary.sales_count,
        by_method=[MethodTotalsOut(**m.__dict__) for m in summary.by_method],
        gross_total=summary.gross_total,
        fee_total=summary.fee_total,
        net_total=summary.net_total,
        received_on_the_day=summary.received_on_the_day,
        to_receive=summary.to_receive,
        net_profit_total=summary.net_profit_total,
        voided_count=summary.voided_count,
        voided_gross=summary.voided_gross,
        expenses_total=summary.expenses_total,
        expenses_count=summary.expenses_count,
        expected_balance=summary.expected_balance,
        has_any_sale_ever=sales_repo.has_any_sale(),
    )
