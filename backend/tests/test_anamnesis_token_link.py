"""O link da anamnese gerado na agenda/ficha fica ligado à cliente e não se multiplica."""

import uuid

from fastapi.testclient import TestClient

from app.main import app

URL = "/api/v1/anamnesis/submissions/token"


def _client():
    client = TestClient(app)
    token = client.post("/dev/login").json()["access_token"]
    return client, {"Authorization": f"Bearer {token}"}


def test_link_fica_ligado_a_cliente_e_reusa_a_ficha_em_aberto() -> None:
    client, h = _client()
    m = uuid.uuid4().hex[:8]
    patient = client.post("/api/v1/patients", json={"name": f"Ficha {m}"}, headers=h).json()

    first = client.post(URL, params={"patient_id": patient["id"], "patient_name": patient["name"]}, headers=h)
    assert first.status_code == 200, first.text
    assert first.json()["patient_id"] == patient["id"]
    assert first.json()["patient_name"] == patient["name"]

    # Segundo clique (outro card, outra tela) devolve a MESMA ficha ainda não preenchida.
    again = client.post(URL, params={"patient_id": patient["id"]}, headers=h).json()
    assert again["id"] == first.json()["id"]


def test_ficha_da_reserva_ganha_a_cliente_quando_ela_e_informada() -> None:
    client, h = _client()
    m = uuid.uuid4().hex[:8]
    booking = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": "2031-03-03T13:00:00Z", "patient_name_hint": f"Novo {m}"},
        headers=h,
    ).json()["id"]
    by_booking = client.post(URL, params={"booking_id": booking}, headers=h).json()
    assert by_booking["patient_id"] is None

    patient = client.post("/api/v1/patients", json={"name": f"Novo {m}"}, headers=h).json()
    linked = client.post(URL, params={"booking_id": booking, "patient_id": patient["id"]}, headers=h).json()
    assert linked["id"] == by_booking["id"]
    assert linked["patient_id"] == patient["id"]
    client.patch(f"/api/v1/bookings/{booking}", json={"status": "CANCELLED"}, headers=h)
