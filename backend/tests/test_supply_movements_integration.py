"""Movimentações de estoque contra o Postgres real.

GET /supplies/movements/recent dava 500 sempre: o repositório chamava
`_scoped_for`, que não existe no TenantRepository. Os testes de estoque
eram só com mock, então ninguém via.
"""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

PROF = uuid.UUID("00000000-0000-0000-0000-000000000001")

pytestmark = pytest.mark.skipif(
    not settings.DEV_AUTH_SECRET, reason="requer DEV_AUTH_SECRET + Postgres real"
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/dev/login")
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _supply(client: TestClient, headers: dict[str, str]) -> str:
    resp = client.post(
        "/api/v1/supplies",
        json={
            "name": f"Ácido hialurônico {uuid.uuid4().hex[:6]}",
            "category": "FILLER",
            "unit_measure": "SERINGA",
            "current_stock": "3.00",
            "min_stock_alert": "1.00",
            "cost_price": "450.00",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_movimentacoes_recentes_listam_entrada_inicial(
    client: TestClient, headers: dict[str, str]
) -> None:
    supply_id = _supply(client, headers)

    resp = client.get("/api/v1/supplies/movements/recent", headers=headers)

    assert resp.status_code == 200, resp.text
    mine = [m for m in resp.json() if m["supply_id"] == supply_id]
    assert [m["movement_type"] for m in mine] == ["ENTRY"]
    assert mine[0]["quantity"] == "3.00"  # I1: dinheiro/quantidade como string


def test_movimentacoes_de_outra_profissional_nao_aparecem(
    client: TestClient, headers: dict[str, str]
) -> None:
    from app.db.session import tenant_session
    from app.repositories.supply_repository import SupplyRepository

    supply_id = uuid.UUID(_supply(client, headers))
    with tenant_session(PROF) as db:
        assert any(m.supply_id == supply_id for m in SupplyRepository(db, PROF).list_movements())
        # mesmo com a conexão no tenant PROF, o filtro do repositório não deixa vazar
        assert SupplyRepository(db, uuid.uuid4()).list_movements() == []
