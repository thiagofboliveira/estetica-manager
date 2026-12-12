"""RV-02: pagamento dividido no motor de lucro (domínio puro, sem banco)."""

from decimal import Decimal

import pytest

from app.domain.financial.calculator import (
    FeePayer,
    FeeRule,
    LineItem,
    PaymentMethod,
    PaymentPart,
    SaleParams,
    SplitBase,
    calculate_sale,
)

D = Decimal
PIX_RULES = [FeeRule(1, 1, D("0.00"))]
CREDIT_RULES = [FeeRule(1, 1, D("3.00")), FeeRule(2, 6, D("5.00")), FeeRule(7, 12, D("8.00"))]
DEBIT_RULES = [FeeRule(1, 1, D("1.99"))]


def _item(price: str = "300.00", cost: str = "30.00") -> LineItem:
    return LineItem(unit_price=D(price), quantity=1, unit_cost_estimated=D(cost), session_costs=[D(cost)])


def _params(
    *,
    split: str = "0.00",
    base: SplitBase = SplitBase.GROSS,
    payer: FeePayer = FeePayer.PROFESSIONAL,
    method: PaymentMethod = PaymentMethod.PIX,
    installments: int = 1,
    rules: list[FeeRule] | None = None,
    anticipates: bool = False,
    anticipation_rate: str | None = None,
) -> SaleParams:
    return SaleParams(
        split_clinic_percentage=D(split),
        split_base=base,
        fee_payer=payer,
        payment_method=method,
        installments=installments,
        discount_amount=D("0.00"),
        fee_rules=rules if rules is not None else PIX_RULES,
        anticipates_all=anticipates,
        anticipation_rate_per_installment=D(anticipation_rate) if anticipation_rate else None,
    )


def _pix_credit(pix: str = "100.00", credit: str = "200.00", installments: int = 3) -> list[PaymentPart]:
    return [
        PaymentPart(PaymentMethod.PIX, 1, D(pix), PIX_RULES),
        PaymentPart(PaymentMethod.CREDIT, installments, D(credit), CREDIT_RULES),
    ]


def test_taxa_e_a_soma_da_taxa_de_cada_parte() -> None:
    # Pix 100 (0%) + crédito 3x de 200 (5%) = 10,00. Se fosse tudo no crédito: 15,00.
    r = calculate_sale([_item()], _params(), _pix_credit())
    assert r.gross_amount == D("300.00")
    assert r.fee_amount == D("10.00")
    assert [p.fee_amount for p in r.payments] == [D("0.00"), D("10.00")]
    assert [p.fee_rate for p in r.payments] == [D("0.00"), D("5.00")]
    assert r.fee_rate == D("3.33")  # efetivo: 10 / 300
    assert r.fee_amount_charged_to_professional == D("10.00")
    assert r.net_profit == D("260.00")  # 300 - 0 (sem repasse) - 10 - 30 (custo)


def test_soma_das_partes_fecha_com_o_valor_da_venda() -> None:
    r = calculate_sale([_item()], _params(), _pix_credit("33.33", "266.67", 12))
    assert sum((p.amount for p in r.payments), D("0.00")) == r.gross_amount
    assert r.fee_amount == sum((p.fee_amount for p in r.payments), D("0.00"))
    assert r.payments[1].fee_rate == D("8.00")  # 12x cai na faixa de 7 a 12


def test_repasse_na_base_bruta_nao_muda_com_a_taxa() -> None:
    r = calculate_sale([_item()], _params(split="30.00", base=SplitBase.GROSS), _pix_credit())
    assert r.split_amount == D("90.00")  # 30% de 300
    assert r.net_profit == D("170.00")  # 300 - 90 - 10 - 30


def test_repasse_liquido_da_taxa_usa_a_taxa_total_da_venda() -> None:
    r = calculate_sale([_item()], _params(split="30.00", base=SplitBase.NET_OF_FEE), _pix_credit())
    assert r.split_amount == D("87.00")  # 30% de (300 - 10)
    assert r.net_profit == D("173.00")  # 300 - 87 - 10 - 30


def test_clinica_paga_a_taxa_a_profissional_nao_desconta() -> None:
    r = calculate_sale([_item()], _params(payer=FeePayer.CLINIC), _pix_credit())
    assert r.fee_amount == D("10.00")
    assert r.fee_amount_charged_to_professional == D("0.00")
    assert r.net_profit == D("270.00")


def test_taxa_dividida_proporcional_ao_repasse() -> None:
    r = calculate_sale([_item()], _params(split="30.00", payer=FeePayer.SPLIT_PRO_RATA), _pix_credit())
    assert r.fee_amount_charged_to_professional == D("7.00")  # 10 x (1 - 30%)


def test_taxa_fixa_e_cobrada_em_cada_transacao() -> None:
    rules = [FeeRule(1, 1, D("0.00"), fixed_fee=D("0.50"))]
    parts = [
        PaymentPart(PaymentMethod.PIX, 1, D("100.00"), rules),
        PaymentPart(PaymentMethod.DEBIT, 1, D("200.00"), DEBIT_RULES + rules[:0]),
    ]
    r = calculate_sale([_item()], _params(), parts)
    assert r.payments[0].fee_amount == D("0.50")  # só a fixa
    assert r.payments[1].fee_amount == D("3.98")  # 1,99% de 200
    assert r.fee_amount == D("4.48")


def test_antecipacao_so_entra_na_parte_do_credito() -> None:
    r = calculate_sale(
        [_item()],
        _params(anticipates=True, anticipation_rate="1.50"),
        _pix_credit(installments=2),
    )
    assert r.payments[0].fee_rate == D("0.00")  # Pix não antecipa
    assert r.payments[1].fee_rate == D("8.00")  # 5% + 1,5% x 2 parcelas
    assert r.fee_amount == D("16.00")


def test_tres_formas_de_pagamento() -> None:
    parts = [
        PaymentPart(PaymentMethod.PIX, 1, D("100.00"), PIX_RULES),
        PaymentPart(PaymentMethod.DEBIT, 1, D("100.00"), DEBIT_RULES),
        PaymentPart(PaymentMethod.CREDIT, 1, D("100.00"), CREDIT_RULES),
    ]
    r = calculate_sale([_item()], _params(), parts)
    assert r.fee_amount == D("4.99")  # 0 + 1,99 + 3,00


def test_soma_diferente_do_valor_da_venda_e_recusada() -> None:
    with pytest.raises(ValueError, match="soma das formas de pagamento"):
        calculate_sale([_item()], _params(), _pix_credit("100.00", "199.99"))
    with pytest.raises(ValueError, match="soma das formas de pagamento"):
        calculate_sale([_item()], _params(), _pix_credit("100.00", "200.01"))


def test_uma_parte_so_ou_valor_zero_e_recusado() -> None:
    with pytest.raises(ValueError, match="pelo menos duas"):
        calculate_sale([_item()], _params(), [PaymentPart(PaymentMethod.PIX, 1, D("300.00"), PIX_RULES)])
    with pytest.raises(ValueError, match="maior que zero"):
        calculate_sale([_item()], _params(), _pix_credit("0.00", "300.00"))


def test_com_desconto_a_soma_das_partes_e_o_valor_depois_do_desconto() -> None:
    params = SaleParams(
        split_clinic_percentage=D("0.00"),
        split_base=SplitBase.GROSS,
        fee_payer=FeePayer.PROFESSIONAL,
        payment_method=PaymentMethod.PIX,
        installments=1,
        discount_amount=D("50.00"),
        fee_rules=PIX_RULES,
    )
    r = calculate_sale([_item()], params, _pix_credit("100.00", "150.00", 1))
    assert r.gross_amount == D("250.00")
    assert r.fee_amount == D("4.50")  # 3% de 150


def test_sem_partes_o_resultado_e_o_de_sempre() -> None:
    sem = calculate_sale([_item()], _params(method=PaymentMethod.CREDIT, installments=3, rules=CREDIT_RULES))
    assert sem.payments == []
    assert sem.fee_amount == D("15.00")  # 5% de 300
    assert sem.fee_rate == D("5.00")
