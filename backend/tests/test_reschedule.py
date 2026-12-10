"""RA-06: remarcar pelo card — o horário antigo é liberado e a confirmação não vale mais."""

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app

SP = ZoneInfo("America/Sao_Paulo")


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _utc(day: date, hhmm: str) -> datetime:
    t = datetime.strptime(hhmm[:5], "%H:%M").time()
    return datetime.combine(day, t).replace(tzinfo=SP).astimezone(UTC)


def _free(client: TestClient, h: dict, day: date, **params) -> list[str]:
    r = client.get("/api/v1/free-slots", params={"date": day.isoformat(), **params}, headers=h)
    assert r.status_code == 200, r.text
    return [s[:5] for s in r.json()["slots"]]


def test_remarcar_reserva_libera_o_horario_antigo_e_zera_a_confirmacao() -> None:
    client = TestClient(app)
    h = _headers(client)
    day = date.today() + timedelta(days=4600 + uuid.uuid4().int % 500)
    slots = _free(client, h, day)
    old, new = slots[0], slots[3]

    created = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": _utc(day, old).isoformat(), "patient_name_hint": "Remarca Teste"},
        headers=h,
    )
    assert created.status_code == 201, created.text
    bid = created.json()["id"]
    assert client.post(f"/api/v1/bookings/{bid}/confirm", headers=h).status_code == 200

    # Ocupado: o horário antigo não aparece... a menos que seja o próprio item sendo remarcado.
    assert old not in _free(client, h, day)
    assert old in _free(client, h, day, exclude_item_id=bid)

    moved = client.patch(
        f"/api/v1/bookings/{bid}", json={"scheduled_at": _utc(day, new).isoformat()}, headers=h
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["confirmed_at"] is None, "a confirmação valia para o horário antigo"

    livres = _free(client, h, day)
    assert old in livres, "o horário antigo deve voltar a ficar livre"
    assert new not in livres


def test_remarcar_para_o_mesmo_horario_mantem_a_confirmacao() -> None:
    client = TestClient(app)
    h = _headers(client)
    day = date.today() + timedelta(days=5200 + uuid.uuid4().int % 500)
    when = _utc(day, _free(client, h, day)[1])
    bid = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": when.isoformat(), "patient_name_hint": "Mesmo Horário"},
        headers=h,
    ).json()["id"]
    client.post(f"/api/v1/bookings/{bid}/confirm", headers=h)
    same = client.patch(f"/api/v1/bookings/{bid}", json={"scheduled_at": when.isoformat()}, headers=h)
    assert same.json()["confirmed_at"] is not None
