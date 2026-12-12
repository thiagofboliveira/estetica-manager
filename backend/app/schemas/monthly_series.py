from app.schemas.base import OutputSchema
from app.schemas.types import MoneyOut


class MonthlyPointOut(OutputSchema):
    year_month: str
    gross_revenue: MoneyOut
    net_profit: MoneyOut
    sale_count: int


class MonthlySeriesOut(OutputSchema):
    months: int
    has_any_data: bool
    points: list[MonthlyPointOut]
