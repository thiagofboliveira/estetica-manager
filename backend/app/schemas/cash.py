from datetime import date

from app.schemas.base import OutputSchema
from app.schemas.types import MoneyOut


class MethodTotalsOut(OutputSchema):
    payment_method: str
    count: int
    gross: MoneyOut
    fee: MoneyOut
    net: MoneyOut
    on_the_day: bool


class CashDayOut(OutputSchema):
    date: date
    sales_count: int
    by_method: list[MethodTotalsOut]
    gross_total: MoneyOut
    fee_total: MoneyOut
    net_total: MoneyOut
    # Previsão (I7): o que DEVE ter entrado no dia. O sistema não lê o extrato do banco.
    received_on_the_day: MoneyOut
    to_receive: MoneyOut
    net_profit_total: MoneyOut
    voided_count: int
    voided_gross: MoneyOut
    expenses_total: MoneyOut
    expenses_count: int
    # Previsão (I7): entra no dia menos as despesas do dia. Não é saldo do banco.
    expected_balance: MoneyOut
    has_any_sale_ever: bool
