"""Profissional cancela atendimento: sai da agenda e a sessão volta ao saldo."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _scheduled_session(client: TestClient, h: dict[str, str], when: datetime) -> str:
    m = uuid.uuid4().hex[:8]
    pat = client.post(
        "/api/v1/patients", json={"name": f"Cancela {m}", "phone": "11987654321"}, headers=h
    )
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Proc Cancela {m}", "price": "100.00", "estimated_cost": "10.00"},
        headers=h,
    )
    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat.json()["id"],
            "type": "SINGLE",
            "items": [{"procedure_id": proc.json()["id"], "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers={**h, "Idempotency-Key": f"cancel-{m}"},
    )
    assert sale.status_code in (200, 201), sale.text
    sid = sale.json()["sessions"][0]["id"]
    r = client.patch(f"/api/v1/sessions/{sid}", json={"scheduled_at": when.isoformat()}, headers=h)
    assert r.status_code == 200, r.text
    return sid


def _agenda_ids(client: TestClient, h: dict[str, str], when: datetime) -> set[str]:
    day = when.date().isoformat()
    r = client.get("/api/v1/sessions", params={"from": day, "to": day}, headers=h)
    assert r.status_code == 200, r.text
    return {i["id"] for i in r.json()}


def test_cancelar_sessao_remove_da_agenda_e_volta_ao_saldo() -> None:
    client = TestClient(app)
    h = _headers(client)
    when = datetime.now(UTC).replace(hour=15, minute=0, second=0, microsecond=0) + timedelta(
        days=900 + uuid.uuid4().int % 200
    )
    sid = _scheduled_session(client, h, when)
    assert sid in _agenda_ids(client, h, when)

    r = client.patch(f"/api/v1/sessions/{sid}", json={"status": "CANCELLED"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "PENDING"
    assert r.json()["scheduled_at"] is None

    assert sid not in _agenda_ids(client, h, when)
    open_pkgs = client.get("/api/v1/packages/open", headers=h).json()
    assert open_pkgs, "a sessão cancelada deve voltar ao saldo para ser reagendada"


def test_cancelar_reserva_remove_da_agenda() -> None:
    client = TestClient(app)
    h = _headers(client)
    when = datetime.now(UTC).replace(hour=16, minute=0, second=0, microsecond=0) + timedelta(
        days=1100 + uuid.uuid4().int % 200
    )
    created = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": when.isoformat(), "patient_name_hint": "Reserva Cancela"},
        headers=h,
    )
    bid = created.json()["id"]
    assert bid in _agenda_ids(client, h, when)

    r = client.patch(f"/api/v1/bookings/{bid}", json={"status": "CANCELLED"}, headers=h)
    assert r.status_code == 200, r.text
    assert bid not in _agenda_ids(client, h, when)
