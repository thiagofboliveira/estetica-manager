"""RV-06: despesa avulsa, total das fixas com vencimento e as saídas do caixa."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _far_day() -> date:
    return date.today() + timedelta(days=11000 + uuid.uuid4().int % 800)


def test_despesa_avulsa_aceita_virgula_e_recusa_valor_invalido() -> None:
    client = TestClient(app)
    h = _headers(client)
    day = _far_day()
    ok = client.post(
        "/api/v1/variable-expenses",
        json={"spent_on": day.isoformat(), "amount": "49,90", "label": "Luvas descartáveis", "category": "Material"},
        headers=h,
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["amount"] == "49.90"  # string (I1)
    client.delete(f"/api/v1/variable-expenses/{ok.json()['id']}", headers=h)

    for bad in ("0", "-5", "abc", ""):
        r = client.post(
            "/api/v1/variable-expenses",
            json={"spent_on": day.isoformat(), "amount": bad, "label": "X"},
            headers=h,
        )
        assert r.status_code == 422, f"{bad!r} deveria ser recusado"
    # float no JSON é recusado: dinheiro chega como texto (I1).
    flt = client.post(
        "/api/v1/variable-expenses",
        json={"spent_on": day.isoformat(), "amount": 49.9, "label": "X"},
        headers=h,
    )
    assert flt.status_code == 422
    sem_nome = client.post(
        "/api/v1/variable-expenses", json={"spent_on": day.isoformat(), "amount": "10", "label": "  "}, headers=h
    )
    assert sem_nome.status_code == 422


def test_lista_do_mes_soma_e_exclui() -> None:
    client = TestClient(app)
    h = _headers(client)
    day = _far_day().replace(day=10)
    ids = []
    for amount, label in (("100.10", "Tráfego pago"), ("20.20", "Uber")):
        r = client.post(
            "/api/v1/variable-expenses",
            json={"spent_on": day.isoformat(), "amount": amount, "label": label},
            headers=h,
        )
        ids.append(r.json()["id"])

    month = day.strftime("%Y-%m")
    listed = client.get("/api/v1/variable-expenses", params={"month": month}, headers=h).json()
    assert listed["month"] == month and listed["count"] == 2
    assert listed["total"] == "120.30"  # soma exata em Decimal, texto no JSON
    assert {i["label"] for i in listed["items"]} == {"Tráfego pago", "Uber"}

    assert client.get("/api/v1/variable-expenses", params={"month": "2026-13"}, headers=h).status_code == 422
    assert client.get("/api/v1/variable-expenses", params={"month": "dezembro"}, headers=h).status_code == 422

    assert client.delete(f"/api/v1/variable-expenses/{ids[0]}", headers=h).status_code == 204
    assert client.delete(f"/api/v1/variable-expenses/{ids[0]}", headers=h).status_code == 404
    after = client.get("/api/v1/variable-expenses", params={"month": month}, headers=h).json()
    assert after["total"] == "20.20"
    client.delete(f"/api/v1/variable-expenses/{ids[1]}", headers=h)


def test_saidas_aparecem_no_caixa_do_dia_com_saldo_negativo() -> None:
    client = TestClient(app)
    h = _headers(client)
    day = _far_day()
    r = client.post(
        "/api/v1/variable-expenses",
        json={"spent_on": day.isoformat(), "amount": "75.25", "label": "Compra de material"},
        headers=h,
    )
    try:
        cash = client.get("/api/v1/cash/day", params={"date": day.isoformat()}, headers=h).json()
        assert cash["sales_count"] == 0
        assert cash["expenses_total"] == "75.25" and cash["expenses_count"] == 1
        assert cash["expected_balance"] == "-75.25"
    finally:
        client.delete(f"/api/v1/variable-expenses/{r.json()['id']}", headers=h)


def test_resumo_das_fixas_divide_a_anual_por_12_e_guarda_o_vencimento() -> None:
    client = TestClient(app)
    h = _headers(client)
    before = Decimal(client.get("/api/v1/fixed-expenses/summary", headers=h).json()["monthly_total"])

    mensal = client.post(
        "/api/v1/fixed-expenses",
        json={"label": f"Aluguel {uuid.uuid4().hex[:6]}", "amount": "1000.00", "periodicity": "MONTHLY", "due_day": 10},
        headers=h,
    )
    anual = client.post(
        "/api/v1/fixed-expenses",
        json={"label": f"Seguro {uuid.uuid4().hex[:6]}", "amount": "1200.00", "periodicity": "YEARLY"},
        headers=h,
    )
    assert mensal.status_code == 201 and anual.status_code == 201
    assert mensal.json()["due_day"] == 10
    assert anual.json()["due_day"] is None  # não informado: nada inventado

    try:
        summary = client.get("/api/v1/fixed-expenses/summary", headers=h).json()
        # R$ 1.000,00 mensal + R$ 1.200,00 anual / 12 = R$ 100,00.
        assert Decimal(summary["monthly_total"]) - before == Decimal("1100.00")
        assert isinstance(summary["monthly_total"], str)
    finally:
        for e in (mensal, anual):
            client.delete(f"/api/v1/fixed-expenses/{e.json()['id']}", headers=h)

    for bad in (0, 32, -1):
        r = client.post(
            "/api/v1/fixed-expenses",
            json={"label": "X", "amount": "10.00", "due_day": bad},
            headers=h,
        )
        assert r.status_code == 422, f"due_day={bad} deveria ser recusado"
