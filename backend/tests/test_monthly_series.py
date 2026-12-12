"""Série mensal (puro): continuidade, soma exata em Decimal, janela."""

from datetime import date
from decimal import Decimal as D

from app.domain.financial.monthly_series import (
    MonthlySaleInput,
    build_monthly_series,
    month_range,
)


def _sale(d: date, gross: str, net: str) -> MonthlySaleInput:
    return MonthlySaleInput(sold_at=d, gross_amount=D(gross), net_profit=D(net))


def test_month_range_atravessa_virada_de_ano() -> None:
    assert month_range(date(2026, 2, 10), 4) == [
        "2025-11",
        "2025-12",
        "2026-01",
        "2026-02",
    ]


def test_serie_continua_com_mes_zerado() -> None:
    points = build_monthly_series(
        [_sale(date(2026, 3, 5), "100.00", "40.00"), _sale(date(2026, 5, 1), "50.00", "20.00")],
        today=date(2026, 5, 20),
        months=3,
    )
    assert [p.year_month for p in points] == ["2026-03", "2026-04", "2026-05"]
    assert points[1].gross_revenue == D("0.00")
    assert points[1].net_profit == D("0.00")
    assert points[1].sale_count == 0


def test_soma_exata_em_centavos() -> None:
    sales = [_sale(date(2026, 5, 2), "0.10", "0.01") for _ in range(3)]
    sales.append(_sale(date(2026, 5, 30), "0.20", "0.02"))
    (p,) = build_monthly_series(sales, today=date(2026, 5, 31), months=1)
    assert p.gross_revenue == D("0.50")
    assert p.net_profit == D("0.05")
    assert p.sale_count == 4


def test_venda_fora_da_janela_e_ignorada() -> None:
    points = build_monthly_series(
        [_sale(date(2025, 1, 1), "999.00", "1.00")], today=date(2026, 5, 1), months=3
    )
    assert all(p.gross_revenue == D("0.00") for p in points)
