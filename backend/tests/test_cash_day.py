"""RV-05: caixa do dia — vendido, entrou no dia, a receber, taxas e estornos."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.domain.financial.cash_day import DaySale, summarize_day
from app.main import app

D = Decimal


def _sale(method: str, gross: str, fee: str, profit: str = "10.00", status: str = "ACTIVE") -> DaySale:
    return DaySale(method, status, D(gross), D(fee), D(profit))


def test_soma_por_forma_e_separa_o_que_entra_no_dia_do_que_fica_a_receber() -> None:
    s = summarize_day(
        [
            _sale("PIX", "200.00", "0.00"),
            _sale("PIX", "100.00", "0.00"),
            _sale("DEBIT", "150.00", "1.50"),
            _sale("CREDIT", "300.00", "9.60"),
        ]
    )
    assert s.sales_count == 4
    assert [m.payment_method for m in s.by_method] == ["PIX", "DEBIT", "CREDIT"]
    pix = s.by_method[0]
    assert (pix.count, pix.gross, pix.net, pix.on_the_day) == (2, D("300.00"), D("300.00"), True)

    assert s.gross_total == D("750.00")
    assert s.fee_total == D("11.10")
    assert s.net_total == D("738.90")
    # Pix + débito entram no dia; crédito fica a receber.
    assert s.received_on_the_day == D("300.00") + D("148.50")
    assert s.to_receive == D("290.40")
    assert s.received_on_the_day + s.to_receive == s.net_total
    assert s.net_profit_total == D("40.00")


def test_cancelada_e_estornada_ficam_fora_dos_totais() -> None:
    s = summarize_day(
        [
            _sale("PIX", "200.00", "0.00"),
            _sale("PIX", "80.00", "0.00", status="CANCELLED"),
            _sale("CREDIT", "120.00", "4.00", status="REFUNDED"),
        ]
    )
    assert s.sales_count == 1
    assert s.gross_total == D("200.00")
    assert (s.voided_count, s.voided_gross) == (2, D("200.00"))


def test_dia_sem_venda_zera_tudo() -> None:
    s = summarize_day([])
    assert (s.sales_count, s.gross_total, s.to_receive, s.voided_count) == (0, D("0.00"), D("0.00"), 0)
    assert s.by_method == []


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _sell(client: TestClient, h: dict, method: str, price: str) -> dict:
    m = uuid.uuid4().hex[:8]
    pat = client.post("/api/v1/patients", json={"name": f"Caixa {m}", "phone": "11987654321"}, headers=h).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Proc Caixa {m}", "price": price, "estimated_cost": "10.00"},
        headers=h,
    ).json()["id"]
    r = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": method,
            "installments": 1,
        },
        headers={**h, "Idempotency-Key": f"cx-{m}"},
    )
    assert r.status_code in (200, 201), r.text
    return r.json()


def _day(client: TestClient, h: dict, day: date | None = None) -> dict:
    params = {"date": day.isoformat()} if day else {}
    r = client.get("/api/v1/cash/day", params=params, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def _method(day: dict, method: str) -> dict:
    return next((m for m in day["by_method"] if m["payment_method"] == method), {"count": 0, "gross": "0.00"})


def test_caixa_do_dia_reflete_vendas_novas_e_tira_as_canceladas() -> None:
    client = TestClient(app)
    h = _headers(client)
    before = _day(client, h)

    pix = _sell(client, h, "PIX", "200.00")
    credit = _sell(client, h, "CREDIT", "300.00")
    after = _day(client, h)

    # Dinheiro vem como string (I1) e o total sobe exatamente o que foi vendido.
    assert Decimal(after["gross_total"]) - Decimal(before["gross_total"]) == D("500.00")
    assert _method(after, "PIX")["count"] - _method(before, "PIX")["count"] == 1
    assert Decimal(after["received_on_the_day"]) - Decimal(before["received_on_the_day"]) == D("200.00")
    # O crédito não entra no dia: fica a receber, já líquido de taxa.
    assert Decimal(after["to_receive"]) > Decimal(before["to_receive"])
    assert after["received_on_the_day"] != after["to_receive"]

    # Cancelar tira do total e passa para "estornadas".
    cancel = client.post(f"/api/v1/sales/{pix['id']}/cancel", headers=h)
    assert cancel.status_code == 200, cancel.text
    final = _day(client, h)
    assert Decimal(after["gross_total"]) - Decimal(final["gross_total"]) == D("200.00")
    assert final["voided_count"] - before["voided_count"] == 1
    assert Decimal(final["voided_gross"]) - Decimal(before["voided_gross"]) == D("200.00")

    # A venda no crédito gera parcelas futuras e o tenant de teste é compartilhado: outros
    # testes (recebíveis) assumem que não há parcelas a prazo. Cancelar limpa o rastro.
    assert client.post(f"/api/v1/sales/{credit['id']}/cancel", headers=h).status_code == 200


def test_dia_sem_vendas_volta_zerado_e_data_invalida_da_422() -> None:
    client = TestClient(app)
    h = _headers(client)
    far = _day(client, h, date.today() + timedelta(days=9000))
    assert far["sales_count"] == 0 and far["by_method"] == []
    assert far["gross_total"] == "0.00" and far["to_receive"] == "0.00"
    assert far["has_any_sale_ever"] is True or far["has_any_sale_ever"] is False
    bad = client.get("/api/v1/cash/day", params={"date": "31-12-2026"}, headers=h)
    assert bad.status_code == 422


def test_saidas_do_dia_entram_no_saldo_previsto() -> None:
    s = summarize_day(
        [_sale("PIX", "200.00", "0.00"), _sale("CREDIT", "300.00", "9.60")],
        expenses=[D("50.00"), D("30.50")],
    )
    assert (s.expenses_total, s.expenses_count) == (D("80.50"), 2)
    # Saldo previsto = o que entra no dia (Pix) menos as saídas. Crédito não entra no dia.
    assert s.expected_balance == D("200.00") - D("80.50")


def test_dia_so_com_despesa_tem_saldo_negativo() -> None:
    s = summarize_day([], expenses=[D("120.00")])
    assert s.expected_balance == D("-120.00")
