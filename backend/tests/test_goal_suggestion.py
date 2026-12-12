"""RN-04: meta do mês sugerida pelo histórico (média dos meses fechados + 10%)."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.domain.financial.goal_suggestion import suggest_monthly_goal
from app.main import app


def test_sem_historico_nao_sugere_nada() -> None:
    r = suggest_monthly_goal([])
    assert r.suggested_goal is None and r.average_revenue is None and r.months_used == 0


def test_media_mais_10_por_cento_arredondada_para_cima_em_100() -> None:
    # média 10.000 → 11.000 exatos
    r = suggest_monthly_goal([Decimal("9000.00"), Decimal("10000.00"), Decimal("11000.00")])
    assert r.average_revenue == Decimal("10000.00")
    assert r.suggested_goal == Decimal("11000.00")
    assert r.months_used == 3
    # média 8.333,33 → 9.166,66 → sobe para 9.200
    r = suggest_monthly_goal([Decimal("8000.00"), Decimal("8000.00"), Decimal("9000.00")])
    assert r.average_revenue == Decimal("8333.33")
    assert r.suggested_goal == Decimal("9200.00")


def test_mes_sem_venda_nao_puxa_a_media_para_baixo() -> None:
    r = suggest_monthly_goal([Decimal("0"), Decimal("0"), Decimal("6000.00")])
    assert r.months_used == 1
    assert r.average_revenue == Decimal("6000.00")
    assert r.suggested_goal == Decimal("6600.00")


def test_valores_saem_como_string_e_nunca_float() -> None:
    client = TestClient(app)
    h = {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}
    res = client.get("/api/v1/financial-settings/goal-suggestion", headers=h)
    assert res.status_code == 200, res.text
    body = res.json()
    assert isinstance(body["months_used"], int)
    for k in ("suggested_goal", "average_revenue"):
        assert body[k] is None or isinstance(body[k], str)


def test_venda_do_mes_passado_entra_na_sugestao() -> None:
    client = TestClient(app)
    h = {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}
    m = uuid.uuid4().hex[:8]
    pat = client.post("/api/v1/patients", json={"name": f"Meta {m}", "phone": "11987654321"}, headers=h).json()["id"]
    proc = client.post(
        "/api/v1/procedures", json={"name": f"Meta {m}", "price": "900.00", "estimated_cost": "10.00"}, headers=h
    ).json()["id"]
    today = date.fromisoformat(client.get("/api/v1/cash/day", headers=h).json()["date"])
    last_month_day = today.replace(day=1) - timedelta(days=1)

    before = client.get("/api/v1/financial-settings/goal-suggestion", headers=h).json()
    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
            "sold_on": last_month_day.isoformat(),
        },
        headers={**h, "Idempotency-Key": f"goal-{uuid.uuid4().hex}"},
    )
    assert sale.status_code in (200, 201), sale.text
    try:
        after = client.get("/api/v1/financial-settings/goal-suggestion", headers=h).json()
        assert after["months_used"] >= 1
        assert Decimal(after["suggested_goal"]) >= Decimal(after["average_revenue"]) * Decimal("1.10")
        # Diferença antes/depois (tenant de teste é compartilhado): a venda pesa na média.
        prev_avg = Decimal(before["average_revenue"] or "0")
        assert Decimal(after["average_revenue"]) > prev_avg or before["months_used"] < after["months_used"]
    finally:
        client.post(f"/api/v1/sales/{sale.json()['id']}/cancel", headers=h)
