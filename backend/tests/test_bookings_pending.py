"""Inbox de novos agendamentos: só futuros, SCHEDULED e não confirmados."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app


def _auth(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create(client: TestClient, headers: dict, when: datetime, name: str) -> str:
    resp = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": when.isoformat(), "patient_name_hint": name},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_pending_lista_apenas_futuros_nao_confirmados() -> None:
    client = TestClient(app)
    h = _auth(client)
    base = datetime.now(UTC) + timedelta(days=700)
    pend = _create(client, h, base, "Pendente Inbox")
    conf = _create(client, h, base + timedelta(hours=2), "Confirmada Inbox")
    canc = _create(client, h, base + timedelta(hours=4), "Cancelada Inbox")
    assert client.post(f"/api/v1/bookings/{conf}/confirm", headers=h).status_code == 200
    assert (
        client.patch(
            f"/api/v1/bookings/{canc}", json={"status": "CANCELLED"}, headers=h
        ).status_code
        == 200
    )

    resp = client.get("/api/v1/bookings/pending", headers=h)
    assert resp.status_code == 200
    ids = {b["id"] for b in resp.json()}
    assert pend in ids
    assert conf not in ids
    assert canc not in ids


def test_pending_exige_autenticacao() -> None:
    assert TestClient(app).get("/api/v1/bookings/pending").status_code in (401, 403)


def test_pending_traz_nome_da_cliente_e_do_procedimento() -> None:
    """N5 (revisão de 11/12): o card do Início mostrava "Procedimento" em vez do serviço."""
    client = TestClient(app)
    h = _auth(client)
    m = uuid.uuid4().hex[:8]
    patient = client.post(
        "/api/v1/patients", json={"name": f"Pendente {m}", "phone": "11987654321"}, headers=h
    ).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Peeling {m}", "price": "150.00", "estimated_cost": "15.00"},
        headers=h,
    ).json()["id"]
    created = client.post(
        "/api/v1/bookings",
        json={
            "scheduled_at": (datetime.now(UTC) + timedelta(days=15000)).isoformat(),
            "patient_id": patient,
            "procedure_id": proc,
        },
        headers=h,
    )
    assert created.json()["procedure_name"] == f"Peeling {m}"

    pending = {b["id"]: b for b in client.get("/api/v1/bookings/pending", headers=h).json()}
    mine = pending[created.json()["id"]]
    assert mine["procedure_name"] == f"Peeling {m}"
    assert mine["patient_name"] == f"Pendente {m}"
