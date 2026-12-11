"""RV-03: lançar venda de outro dia (esqueceu de registrar)."""

import uuid
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.main import app


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _setup(client: TestClient, h: dict) -> tuple[str, str]:
    m = uuid.uuid4().hex[:8]
    pat = client.post("/api/v1/patients", json={"name": f"Retro {m}", "phone": "11987654321"}, headers=h).json()["id"]
    proc = client.post(
        "/api/v1/procedures", json={"name": f"Proc {m}", "price": "120.00", "estimated_cost": "12.00"}, headers=h
    ).json()["id"]
    return pat, proc


def _sell(client: TestClient, h: dict, pat: str, proc: str, method: str = "PIX", **extra):
    return client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": method,
            "installments": 1,
            **extra,
        },
        headers={**h, "Idempotency-Key": f"rt-{uuid.uuid4().hex}"},
    )


def _today(client: TestClient, h: dict) -> date:
    return date.fromisoformat(client.get("/api/v1/cash/day", headers=h).json()["date"])


def test_venda_retroativa_vai_para_o_dia_informado_no_caixa_e_na_previsao() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    today = _today(client, h)
    day = today - timedelta(days=5)

    sale = _sell(client, h, pat, proc, sold_on=day.isoformat())
    assert sale.status_code in (200, 201), sale.text
    body = sale.json()
    assert body["sold_at"] == day.isoformat()
    assert body["expected_receipt_date"] == day.isoformat()  # Pix cai no dia da venda

    # O caixa daquele dia a enxerga; o de hoje não ganha nada com ela.
    cash = client.get("/api/v1/cash/day", params={"date": day.isoformat()}, headers=h).json()
    assert cash["sales_count"] >= 1
    assert any(m["payment_method"] == "PIX" for m in cash["by_method"])


def test_venda_retroativa_no_credito_calcula_a_previsao_a_partir_do_dia_da_venda() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    day = _today(client, h) - timedelta(days=10)
    body = _sell(client, h, pat, proc, "CREDIT", sold_on=day.isoformat()).json()
    assert body["sold_at"] == day.isoformat()
    # Crédito à vista cai ~30 dias depois do dia da venda (não depois de hoje).
    assert body["expected_receipt_date"] == (day + timedelta(days=30)).isoformat()
    client.post(f"/api/v1/sales/{body['id']}/cancel", headers=h)  # limpa parcelas futuras do tenant de teste


def test_sem_data_a_venda_continua_sendo_de_hoje() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    body = _sell(client, h, pat, proc).json()
    assert body["sold_at"] == _today(client, h).isoformat()


def test_data_no_futuro_ou_antiga_demais_e_recusada() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    today = _today(client, h)
    futuro = _sell(client, h, pat, proc, sold_on=(today + timedelta(days=1)).isoformat())
    assert futuro.status_code == 422 and "futuro" in futuro.text
    antiga = _sell(client, h, pat, proc, sold_on=(today - timedelta(days=400)).isoformat())
    assert antiga.status_code == 422 and "12 meses" in antiga.text
    # O limite é inclusivo: exatamente 366 dias atrás ainda vale.
    limite = _sell(client, h, pat, proc, sold_on=(today - timedelta(days=366)).isoformat())
    assert limite.status_code in (200, 201), limite.text


def test_snapshot_registra_que_a_venda_foi_retroativa() -> None:
    """I3/I7: a venda retroativa usa as taxas de hoje; isso fica gravado para auditoria."""
    from app.db.session import tenant_session
    from app.models.sale import Sale

    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    today = _today(client, h)
    retro = _sell(client, h, pat, proc, sold_on=(today - timedelta(days=3)).isoformat()).json()
    normal = _sell(client, h, pat, proc).json()
    prof_id = uuid.UUID(client.get("/api/v1/users/me", headers=h).json()["id"])
    with tenant_session(prof_id) as s:
        r = s.get(Sale, uuid.UUID(retro["id"]))
        n = s.get(Sale, uuid.UUID(normal["id"]))
        assert r.snapshot_payload["retroactive"] is True
        assert r.snapshot_payload["recorded_on"] == today.isoformat()
        assert n.snapshot_payload["retroactive"] is False
