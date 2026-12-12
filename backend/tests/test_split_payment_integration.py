"""RV-02: venda paga em mais de uma forma, contra o Postgres real."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import get_tenant_session
from app.main import app
from app.models.listeners import ImmutableFieldError
from app.models.sale_payment import SalePayment

pytestmark = pytest.mark.skipif(not settings.DEV_AUTH_SECRET, reason="requer Postgres real")

D = Decimal
PROFESSIONAL_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _setup(client: TestClient, h: dict, price: str = "300.00") -> tuple[str, str]:
    m = uuid.uuid4().hex[:8]
    pat = client.post("/api/v1/patients", json={"name": f"Split {m}", "phone": "11987654321"}, headers=h).json()["id"]
    proc = client.post(
        "/api/v1/procedures", json={"name": f"Proc {m}", "price": price, "estimated_cost": "30.00"}, headers=h
    ).json()["id"]
    return pat, proc


def _sell(client: TestClient, h: dict, pat: str, proc: str, key: str | None = None, **body):
    payload = {
        "patient_id": pat,
        "type": "SINGLE",
        "items": [{"procedure_id": proc, "quantity": 1}],
        **body,
    }
    return client.post(
        "/api/v1/sales", json=payload, headers={**h, "Idempotency-Key": key or f"sp-{uuid.uuid4().hex}"}
    )


def _fee_for(rules: list[dict], method: str, installments: int, amount: Decimal) -> Decimal:
    """Taxa esperada, calculada aqui de forma independente com as regras reais do tenant."""
    for r in rules:
        if r["payment_method"] == method and r["installments_min"] <= installments <= r["installments_max"]:
            return (amount * D(r["fee_percentage"]) / 100 + D(r["fixed_fee"])).quantize(D("0.01"), rounding="ROUND_HALF_UP")
    return D("0.00")


def _cancel(client: TestClient, h: dict, sale_id: str) -> None:
    client.post(f"/api/v1/sales/{sale_id}/cancel", headers=h)


def test_venda_dividida_grava_as_formas_e_a_taxa_de_cada_uma() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    rules = client.get("/api/v1/payment-fee-rules", headers=h).json()

    res = _sell(
        client, h, pat, proc,
        payments=[
            {"payment_method": "PIX", "amount": "100.00"},
            {"payment_method": "CREDIT", "installments": 3, "amount": "200.00"},
        ],
    )
    assert res.status_code == 201, res.text
    sale = res.json()
    try:
        assert sale["gross_amount"] == "300.00"
        # A forma principal da venda é a de maior valor.
        assert sale["payment_method"] == "CREDIT" and sale["installments"] == 3

        pays = sale["payments"]
        assert [(p["payment_method"], p["amount"], p["installments"]) for p in pays] == [
            ("PIX", "100.00", 1),
            ("CREDIT", "200.00", 3),
        ]
        expected = [_fee_for(rules, "PIX", 1, D("100.00")), _fee_for(rules, "CREDIT", 3, D("200.00"))]
        assert [D(p["fee_amount"]) for p in pays] == expected
        assert D(sale["fee_amount_applied"]) == sum(expected, D("0.00"))
        assert sum((D(p["amount"]) for p in pays), D("0.00")) == D(sale["gross_amount"])

        # A previsão de recebimento da venda é a da ÚLTIMA parte (crédito 3x = D+90).
        sold = date.fromisoformat(sale["sold_at"])
        assert sale["expected_receipt_date"] == (sold + timedelta(days=90)).isoformat()
        assert pays[0]["expected_receipt_date"] == sold.isoformat()

        # Lê de volta: o que foi gravado é o que a API devolve.
        again = client.get(f"/api/v1/sales/{sale['id']}", headers=h).json()
        assert [p["fee_amount"] for p in again["payments"]] == [p["fee_amount"] for p in pays]
    finally:
        _cancel(client, h, sale["id"])


def _q(v: Decimal) -> Decimal:
    return v.quantize(D("0.01"), rounding="ROUND_HALF_UP")


def test_lucro_da_venda_dividida_usa_a_taxa_total_com_a_configuracao_real() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    cfg = client.get("/api/v1/financial-settings", headers=h).json()
    sale = _sell(
        client, h, pat, proc,
        payments=[
            {"payment_method": "PIX", "amount": "150.00"},
            {"payment_method": "DEBIT", "amount": "150.00"},
        ],
    ).json()
    try:
        gross, fee = D(sale["gross_amount"]), D(sale["fee_amount_applied"])
        rate = D(cfg["split_clinic_percentage"])
        base = gross - fee if cfg["split_base"] == "NET_OF_FEE" else gross
        split = _q(base * rate / 100)
        charged = {"PROFESSIONAL": fee, "CLINIC": D("0.00"), "SPLIT_PRO_RATA": _q(fee * (1 - rate / 100))}[
            cfg["fee_payer"]
        ]
        assert D(sale["net_profit"]) == gross - split - charged - D("30.00")
        # A taxa congelada na venda é a da configuração de HOJE; guardada, não relida (I3).
        assert sale["fee_payer_applied"] == cfg["fee_payer"]
        assert sale["split_base_applied"] == cfg["split_base"]
    finally:
        _cancel(client, h, sale["id"])


def test_soma_que_nao_fecha_e_recusada_com_mensagem_clara() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    res = _sell(
        client, h, pat, proc,
        payments=[
            {"payment_method": "PIX", "amount": "100.00"},
            {"payment_method": "CREDIT", "amount": "100.00"},
        ],
    )
    assert res.status_code == 422
    assert "soma das formas de pagamento" in res.json()["detail"]


@pytest.mark.parametrize(
    "body, trecho",
    [
        ({"payments": [{"payment_method": "PIX", "amount": "300.00"}]}, "pelo menos duas"),
        (
            {"payments": [{"payment_method": "PIX", "amount": "100.00"}, {"payment_method": "PIX", "amount": "200.00"}]},
            "só pode aparecer uma vez",
        ),
        (
            {"payments": [{"payment_method": "PIX", "installments": 2, "amount": "100.00"}, {"payment_method": "CASH", "amount": "200.00"}]},
            "Só o crédito pode ser parcelado",
        ),
        (
            {"payments": [{"payment_method": "PIX", "amount": "0.00"}, {"payment_method": "CASH", "amount": "300.00"}]},
            "maior que zero",
        ),
        (
            {"payment_method": "PIX", "payments": [{"payment_method": "PIX", "amount": "100.00"}, {"payment_method": "CASH", "amount": "200.00"}]},
            "OU a lista",
        ),
        ({}, "Informe a forma de pagamento"),
    ],
)
def test_entradas_invalidas_sao_recusadas(body: dict, trecho: str) -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    res = _sell(client, h, pat, proc, **body)
    assert res.status_code == 422, res.text
    assert trecho in res.text


def test_venda_de_uma_forma_so_continua_igual_e_sem_partes() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    res = _sell(client, h, pat, proc, payment_method="PIX", installments=1)
    assert res.status_code == 201, res.text
    sale = res.json()
    try:
        assert sale["payments"] == []
        assert sale["payment_method"] == "PIX"
    finally:
        _cancel(client, h, sale["id"])


def test_mesma_chave_e_mesmas_formas_devolve_a_mesma_venda() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    key = f"sp-idem-{uuid.uuid4().hex}"
    pays = [{"payment_method": "PIX", "amount": "100.00"}, {"payment_method": "CASH", "amount": "200.00"}]
    first = _sell(client, h, pat, proc, key, payments=pays)
    assert first.status_code == 201, first.text
    try:
        again = _sell(client, h, pat, proc, key, payments=pays)
        assert again.status_code == 200
        assert again.json()["id"] == first.json()["id"]
        assert len(again.json()["payments"]) == 2  # sem duplicar as partes

        # Mesma chave com formas diferentes: a intenção mudou -> 409, nunca ignorado.
        other = [{"payment_method": "PIX", "amount": "50.00"}, {"payment_method": "CASH", "amount": "250.00"}]
        assert _sell(client, h, pat, proc, key, payments=other).status_code == 409
    finally:
        _cancel(client, h, first.json()["id"])


def test_forma_de_pagamento_gravada_nao_pode_ser_alterada() -> None:
    """I3: como a venda foi paga é snapshot — UPDATE direto é barrado."""
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    sale = _sell(
        client, h, pat, proc,
        payments=[{"payment_method": "PIX", "amount": "100.00"}, {"payment_method": "CASH", "amount": "200.00"}],
    ).json()
    gen = get_tenant_session(PROFESSIONAL_ID)
    session = next(gen)
    try:
        row = session.query(SalePayment).filter(SalePayment.sale_id == uuid.UUID(sale["id"])).first()  # noqa: TID251
        assert row is not None
        row.amount = D("1.00")
        with pytest.raises(ImmutableFieldError):
            session.flush()
    finally:
        session.rollback()
        gen.close()
        _cancel(client, h, sale["id"])
