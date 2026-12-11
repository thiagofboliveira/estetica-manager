"""RV-07: o simulador mostra imposto e custo do tempo como ESTIMATIVA, sem tocar a venda real."""

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.money import money
from app.main import app


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _procedure(client: TestClient, h: dict, **extra) -> str:
    m = uuid.uuid4().hex[:8]
    r = client.post(
        "/api/v1/procedures",
        json={"name": f"Sim {m}", "price": "200.00", "estimated_cost": "20.00", **extra},
        headers=h,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _simulate(client: TestClient, h: dict, **body) -> dict:
    r = client.post("/api/v1/sales/simulate", json={"payment_method": "PIX", **body}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_imposto_e_calculado_sobre_o_valor_cobrado() -> None:
    client = TestClient(app)
    h = _headers(client)
    proc = _procedure(client, h)
    base = _simulate(client, h, procedure_id=proc)
    taxed = _simulate(client, h, procedure_id=proc, tax_rate_percent="6")

    assert base["tax_amount"] is None  # sem alíquota, nada é inventado
    gross = Decimal(taxed["gross_amount"])
    assert Decimal(taxed["tax_amount"]) == money(gross * Decimal("0.06"))
    assert taxed["tax_amount"] == "12.00"  # 6% de R$ 200,00
    # O lucro da simulação (o do cálculo da venda) não muda por causa da estimativa.
    assert taxed["net_profit"] == base["net_profit"]
    expected = Decimal(taxed["net_profit"]) - Decimal(taxed["tax_amount"])
    if taxed["time_cost"] is not None:
        expected -= Decimal(taxed["time_cost"])
    assert Decimal(taxed["profit_after_estimates"]) == expected


def test_custo_do_tempo_usa_a_duracao_do_procedimento() -> None:
    client = TestClient(app)
    h = _headers(client)
    # Expediente definido, para haver custo da hora (e restaurado ao final).
    antes = client.get("/api/v1/schedule/hours", headers=h).json()["days"]
    days = [
        {"weekday": d, "is_open": d < 5, "start_time": "08:00:00", "end_time": "18:00:00"} for d in range(7)
    ]
    assert client.put("/api/v1/schedule/hours", json={"days": days}, headers=h).status_code == 200
    fixed = client.post(
        "/api/v1/fixed-expenses",
        json={"label": f"Aluguel sim {uuid.uuid4().hex[:6]}", "amount": "1000.00", "periodicity": "MONTHLY"},
        headers=h,
    )
    try:
        curto = _simulate(client, h, procedure_id=_procedure(client, h, duration_minutes=30))
        longo = _simulate(client, h, procedure_id=_procedure(client, h, duration_minutes=120))
        sem = _simulate(client, h, procedure_id=_procedure(client, h))

        assert curto["hour_cost"] is not None and curto["hour_cost"] == longo["hour_cost"]
        assert curto["duration_minutes"] == 30 and longo["duration_minutes"] == 120
        assert Decimal(longo["time_cost"]) > Decimal(curto["time_cost"])
        # 4x o tempo = ~4x o custo (diferença só de arredondamento de centavos).
        assert abs(Decimal(longo["time_cost"]) - 4 * Decimal(curto["time_cost"])) <= Decimal("0.04")
        assert longo["duration_is_default"] is False
        # Sem duração cadastrada: usa a padrão da agenda e AVISA.
        assert sem["duration_is_default"] is True
    finally:
        client.delete(f"/api/v1/fixed-expenses/{fixed.json()['id']}", headers=h)
        client.put("/api/v1/schedule/hours", json={"days": antes}, headers=h)


def test_sem_horario_definido_explica_em_vez_de_inventar_custo_da_hora() -> None:
    client = TestClient(app)
    h = _headers(client)
    antes = client.get("/api/v1/schedule/hours", headers=h).json()["days"]
    closed = [{"weekday": d, "is_open": False, "start_time": "08:00:00", "end_time": "18:00:00"} for d in range(7)]
    client.put("/api/v1/schedule/hours", json={"days": closed}, headers=h)
    try:
        r = _simulate(client, h, procedure_id=_procedure(client, h))
        assert r["hour_cost"] is None and r["time_cost"] is None
        assert "horário de funcionamento" in r["estimates_note"]
    finally:
        client.put("/api/v1/schedule/hours", json={"days": antes}, headers=h)


def test_aliquota_invalida_e_recusada() -> None:
    client = TestClient(app)
    h = _headers(client)
    proc = _procedure(client, h)
    for bad in ("-1", "101", "abc"):
        r = client.post(
            "/api/v1/sales/simulate",
            json={"procedure_id": proc, "payment_method": "PIX", "tax_rate_percent": bad},
            headers=h,
        )
        assert r.status_code == 422, f"alíquota {bad!r} deveria ser recusada"
    ok = _simulate(client, h, procedure_id=proc, tax_rate_percent="6,5%")  # vírgula e % são aceitos
    assert ok["tax_amount"] == "13.00"


def test_estimativas_nao_vazam_para_o_lucro_da_venda_real() -> None:
    """I3: o lucro congelado da venda é o do cálculo, sem imposto nem custo do tempo."""
    client = TestClient(app)
    h = _headers(client)
    proc = _procedure(client, h)
    sim = _simulate(client, h, procedure_id=proc, tax_rate_percent="10")
    m = uuid.uuid4().hex[:8]
    pat = client.post("/api/v1/patients", json={"name": f"Sim {m}", "phone": "11987654321"}, headers=h).json()["id"]
    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers={**h, "Idempotency-Key": f"sim-{m}"},
    )
    assert sale.status_code in (200, 201), sale.text
    assert sale.json()["net_profit"] == sim["net_profit"]
    assert sale.json()["net_profit"] != sim["profit_after_estimates"]
