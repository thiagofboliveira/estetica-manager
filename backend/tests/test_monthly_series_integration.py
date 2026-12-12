"""Integração REAL: GET /reports/monthly (tenant compartilhado: testa por diferença)."""

import uuid
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

pytestmark = pytest.mark.skipif(
    not settings.DEV_AUTH_SECRET, reason="requer DEV_AUTH_SECRET + Postgres real"
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/dev/login")
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _series(client, headers, months=6) -> dict:
    resp = client.get(f"/api/v1/reports/monthly?months={months}", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_serie_continua_valores_string_e_venda_entra_e_sai(client, auth_headers) -> None:
    before = _series(client, auth_headers, 12)
    assert before["months"] == 12
    assert len(before["points"]) == 12
    months = [p["year_month"] for p in before["points"]]
    assert months == sorted(set(months))  # contínuo e crescente
    for p in before["points"]:
        assert isinstance(p["gross_revenue"], str)
        assert isinstance(p["net_profit"], str)

    patient = client.post(
        "/api/v1/patients",
        json={"name": f"Paciente Serie {uuid.uuid4()}"},
        headers=auth_headers,
    ).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={
            "name": f"Proc Serie {uuid.uuid4()}",
            "price": "123.45",
            "estimated_cost": "10.00",
        },
        headers=auth_headers,
    ).json()["id"]
    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": patient,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers=auth_headers,
    )
    assert sale.status_code == 201, sale.text
    sale_id = sale.json()["id"]
    try:
        after = _series(client, auth_headers, 12)
        b, a = before["points"][-1], after["points"][-1]
        assert D(a["gross_revenue"]) - D(b["gross_revenue"]) == D("123.45")
        assert a["sale_count"] - b["sale_count"] == 1
        assert after["has_any_data"] is True
    finally:
        r = client.post(f"/api/v1/sales/{sale_id}/cancel", headers=auth_headers)
        assert r.status_code == 200, r.text

    final = _series(client, auth_headers, 12)
    assert final["points"][-1]["gross_revenue"] == before["points"][-1]["gross_revenue"]
    assert final["points"][-1]["sale_count"] == before["points"][-1]["sale_count"]


def test_months_invalido_422(client, auth_headers) -> None:
    resp = client.get("/api/v1/reports/monthly?months=0", headers=auth_headers)
    assert resp.status_code == 422
