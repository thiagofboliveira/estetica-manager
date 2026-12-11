"""RV-07: estimativas do simulador (domínio puro). Nunca entram no lucro real da venda."""

from datetime import time
from decimal import Decimal

import pytest

from app.domain.financial.price_estimates import (
    WorkDayHours,
    estimate,
    hour_cost,
    monthly_work_hours,
    tax_amount,
    time_cost,
    weekly_work_minutes,
)

D = Decimal


def _weekdays() -> list[WorkDayHours]:
    """Segunda a sexta, 08h às 18h com 1h de almoço = 9h por dia."""
    open_day = WorkDayHours(True, time(8), time(18), time(12), time(13))
    closed = WorkDayHours(False, time(8), time(18))
    return [open_day] * 5 + [closed, closed]


def test_horas_de_expediente_descontam_o_almoco_e_ignoram_dia_fechado() -> None:
    assert weekly_work_minutes(_weekdays()) == 5 * 9 * 60
    # 45 h por semana x 52 / 12 = 195 h por mês
    assert monthly_work_hours(_weekdays()) == D("195")


def test_sem_expediente_nao_ha_custo_da_hora() -> None:
    assert monthly_work_hours([]) is None
    assert monthly_work_hours([WorkDayHours(False, time(8), time(18))]) is None
    assert hour_cost(D("3000.00"), None) is None


def test_custo_da_hora_e_do_tempo_do_atendimento() -> None:
    per_hour = hour_cost(D("3000.00"), monthly_work_hours(_weekdays()))
    assert per_hour == D("15.38")  # 3000 / 195
    assert time_cost(per_hour, 60) == D("15.38")
    assert time_cost(per_hour, 90) == D("23.07")  # 15,38 x 1,5 = 23,07


def test_imposto_sobre_o_faturamento_sem_float() -> None:
    assert tax_amount(D("200.00"), D("6.00")) == D("12.00")
    assert tax_amount(D("199.99"), D("6.00")) == D("12.00")  # 11,9994 -> 12,00
    assert tax_amount(D("200.00"), D("0")) == D("0.00")
    with pytest.raises(ValueError):
        tax_amount(D("200.00"), D("-1"))


def test_lucro_depois_das_estimativas() -> None:
    est = estimate(
        gross=D("200.00"),
        net_profit=D("150.00"),
        tax_rate_percent=D("6.00"),
        monthly_fixed=D("3000.00"),
        days=_weekdays(),
        duration_minutes=90,
        default_duration_minutes=30,
    )
    assert est.tax_amount == D("12.00")
    assert est.hour_cost == D("15.38")
    assert est.time_cost == D("23.07")
    assert est.duration_is_default is False
    # 150,00 - 12,00 - 23,07
    assert est.profit_after_estimates == D("114.93")


def test_sem_duracao_cadastrada_usa_a_padrao_e_avisa() -> None:
    est = estimate(
        gross=D("100.00"),
        net_profit=D("80.00"),
        tax_rate_percent=None,
        monthly_fixed=D("3000.00"),
        days=_weekdays(),
        duration_minutes=None,
        default_duration_minutes=30,
    )
    assert est.duration_minutes == 30 and est.duration_is_default is True
    assert est.time_cost == D("7.69")  # 15,38 / 2
    assert est.tax_amount is None
    assert est.profit_after_estimates == D("72.31")


def test_sem_nenhuma_estimativa_nao_inventa_lucro() -> None:
    """Sem alíquota e sem expediente definido, não há o que estimar: nada de número inventado."""
    est = estimate(
        gross=D("100.00"),
        net_profit=D("80.00"),
        tax_rate_percent=None,
        monthly_fixed=D("3000.00"),
        days=[],
        duration_minutes=60,
        default_duration_minutes=30,
    )
    assert est.profit_after_estimates is None and est.hour_cost is None and est.time_cost is None
