"""RA-01: duração por procedimento — agenda e página pública respeitam o tempo."""

import random
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app
from tests.test_public_booking_concurrency import _setup_public_agenda

SP = ZoneInfo("America/Sao_Paulo")


def _utc(day: date, hhmm: str) -> str:
    t = datetime.strptime(hhmm, "%H:%M").time()
    return datetime.combine(day, t).replace(tzinfo=SP).astimezone(UTC).isoformat()


def _new_procedure(client: TestClient, headers: dict, **extra) -> dict:
    r = client.post(
        "/api/v1/procedures",
        json={
            "name": f"Proc Duração {random.randint(1000, 9999)}",
            "type": "SERVICE",
            "price": "300.00",
            "estimated_cost": "30.00",
            "session_plan": "SINGLE",
            **extra,
        },
        headers=headers,
    )
    return r


def test_duracao_e_gravada_e_validada() -> None:
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}

    ok = _new_procedure(client, headers, duration_minutes=90)
    assert ok.status_code == 201, ok.text
    assert ok.json()["duration_minutes"] == 90

    sem = _new_procedure(client, headers)
    assert sem.status_code == 201
    assert sem.json()["duration_minutes"] is None  # sem valor inventado

    curto = _new_procedure(client, headers, duration_minutes=3)
    assert curto.status_code == 422
    longo = _new_procedure(client, headers, duration_minutes=9999)
    assert longo.status_code == 422


def test_horarios_publicos_respeitam_a_duracao_do_procedimento() -> None:
    client = TestClient(app)
    slug = f"dra-duracao-{random.randint(10000, 99999)}"
    headers, _, _ = _setup_public_agenda(client, slug)
    longo = _new_procedure(client, headers, duration_minutes=240).json()["id"]
    day = date.today() + timedelta(days=3000 + random.randint(1, 500))

    padrao = client.get(f"/api/v1/public/agenda/{slug}/slots", params={"date": day.isoformat()}).json()
    com_duracao = client.get(
        f"/api/v1/public/agenda/{slug}/slots",
        params={"date": day.isoformat(), "procedure_id": longo},
    ).json()

    assert 0 < len(com_duracao) < len(padrao), "4 h não cabem em todos os horários"
    assert set(com_duracao) <= set(padrao)

    # O último horário padrão não comporta 4 h: a reserva é recusada, não aceita em silêncio.
    r = client.post(
        f"/api/v1/public/agenda/{slug}/bookings",
        json={
            "procedure_id": longo,
            "scheduled_at": _utc(day, padrao[-1]),
            "patient_name": "Paciente Duração",
            "patient_phone": f"1198{random.randint(1000000, 9999999)}",
        },
    )
    assert r.status_code == 409, r.text


def test_compromisso_longo_bloqueia_o_tempo_todo_na_agenda_interna() -> None:
    client = TestClient(app)
    slug = f"dra-duracao-{random.randint(10000, 99999)}"
    headers, _, _ = _setup_public_agenda(client, slug)
    longo = _new_procedure(client, headers, duration_minutes=120).json()["id"]
    day = date.today() + timedelta(days=3600 + random.randint(1, 500))

    antes = client.get("/api/v1/free-slots", params={"date": day.isoformat()}, headers=headers).json()["slots"]
    assert len(antes) >= 4
    inicio = antes[0]

    r = client.post(
        "/api/v1/bookings",
        json={
            "scheduled_at": _utc(day, inicio[:5]),
            "patient_name_hint": "Reserva Longa",
            "procedure_id": longo,
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text

    depois = client.get("/api/v1/free-slots", params={"date": day.isoformat()}, headers=headers).json()["slots"]
    # 120 min ocupados = pelo menos 4 horários de 30 min a menos (sem contar o intervalo).
    assert len(antes) - len(depois) >= 4


def test_duracao_pode_ser_alterada_e_removida() -> None:
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}
    pid = _new_procedure(client, headers, duration_minutes=60).json()["id"]

    up = client.patch(f"/api/v1/procedures/{pid}", json={"duration_minutes": 45}, headers=headers)
    assert up.status_code == 200, up.text
    assert up.json()["duration_minutes"] == 45

    cleared = client.patch(f"/api/v1/procedures/{pid}", json={"duration_minutes": None}, headers=headers)
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["duration_minutes"] is None
