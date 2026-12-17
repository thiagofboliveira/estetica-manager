"""RA-04: horário por dia, almoço, folgas e bloqueios valem para o link público e o Modo Ocupado."""

import random
from datetime import UTC, date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.db.session import tenant_session
from app.main import app
from app.repositories.schedule import WorkDayRepository
from tests.test_public_booking_concurrency import _setup_public_agenda

SP = ZoneInfo("America/Sao_Paulo")


@pytest.fixture(autouse=True)
def _restaura_horario_e_bloqueios():
    """Estes testes mexem no horário da profissional de teste, que é compartilhado: outros
    testes escolhem dias futuros ao acaso e quebrariam num domingo fechado. Restaura o
    horário e apaga os bloqueios ao final de cada teste."""
    client = TestClient(app)
    h = {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}
    antes = client.get("/api/v1/schedule/hours", headers=h).json()
    yield
    if antes["configured"]:
        client.put("/api/v1/schedule/hours", json={"days": antes["days"]}, headers=h)
    else:
        # Volta a "nunca salvo" (salvar a sugestão fecharia o domingo para os outros testes).
        prof_id = UUID(client.get("/api/v1/users/me", headers=h).json()["id"])
        with tenant_session(prof_id) as session:
            WorkDayRepository(session, prof_id).delete_all()
    for b in client.get("/api/v1/schedule/blocks", headers=h).json():
        client.delete(f"/api/v1/schedule/blocks/{b['id']}", headers=h)


def _days(**override: dict) -> list[dict]:
    base = {"is_open": True, "start_time": "08:00:00", "end_time": "18:00:00"}
    return [{"weekday": d, **base, **override.get(str(d), {})} for d in range(7)]


def _put(client: TestClient, h: dict, days: list[dict]):
    return client.put("/api/v1/schedule/hours", json={"days": days}, headers=h)


def _slots(client: TestClient, slug: str, day: date) -> list[str]:
    r = client.get(f"/api/v1/public/agenda/{slug}/slots", params={"date": day.isoformat()})
    assert r.status_code == 200, r.text
    return r.json()


def _future_day(weekday: int) -> date:
    d = date.today() + timedelta(days=6500 + random.randint(0, 300))
    while d.weekday() != weekday:
        d += timedelta(days=1)
    return d


def _setup(client: TestClient) -> tuple[str, dict]:
    slug = f"dra-horario-{random.randint(10000, 99999)}"
    headers, _, _ = _setup_public_agenda(client, slug)
    return slug, headers


def test_horario_comeca_nao_configurado_e_vira_configuracao_ao_salvar() -> None:
    client = TestClient(app)
    _, h = _setup(client)
    first = client.get("/api/v1/schedule/hours", headers=h).json()
    # Pode já estar configurado por outro teste (banco compartilhado): só valida o formato.
    assert len(first["days"]) == 7
    saved = _put(client, h, _days())
    assert saved.status_code == 200, saved.text
    assert saved.json()["configured"] is True
    assert [d["weekday"] for d in saved.json()["days"]] == list(range(7))


def test_dia_fechado_nao_oferece_horario() -> None:
    client = TestClient(app)
    slug, h = _setup(client)
    domingo = _future_day(6)
    segunda = _future_day(0)
    assert _put(client, h, _days(**{"6": {"is_open": False}})).status_code == 200

    assert _slots(client, slug, domingo) == []
    assert len(_slots(client, slug, segunda)) > 0
    # O Modo Ocupado (agenda interna) respeita o mesmo horário.
    internal = client.get("/api/v1/free-slots", params={"date": domingo.isoformat()}, headers=h)
    assert internal.json()["slots"] == []


def test_almoco_nao_oferece_horario_dentro_do_intervalo() -> None:
    client = TestClient(app)
    slug, h = _setup(client)
    quarta = _future_day(2)
    almoco = {"break_start": "12:00:00", "break_end": "13:30:00"}
    assert _put(client, h, _days(**{"2": almoco})).status_code == 200

    slots = _slots(client, slug, quarta)
    assert slots, "o resto do dia segue livre"
    for s in slots:
        hh, mm = int(s[:2]), int(s[3:5])
        minutes = hh * 60 + mm
        assert not (12 * 60 <= minutes < 13 * 60 + 30), f"{s} cai no almoço"


def test_folga_do_dia_todo_e_bloqueio_parcial() -> None:
    client = TestClient(app)
    slug, h = _setup(client)
    assert _put(client, h, _days()).status_code == 200
    sexta = _future_day(4)
    sabado = _future_day(5)

    def block(day: date, start: str, end: str, reason: str):
        t0 = datetime.fromisoformat(f"{day.isoformat()}T{start}").replace(tzinfo=SP)
        t1 = datetime.fromisoformat(f"{day.isoformat()}T{end}").replace(tzinfo=SP)
        return client.post(
            "/api/v1/schedule/blocks",
            json={"starts_at": t0.astimezone(UTC).isoformat(), "ends_at": t1.astimezone(UTC).isoformat(), "reason": reason},
            headers=h,
        )

    folga = block(sexta, "00:00:00", "23:59:59", "Feriado")
    assert folga.status_code == 201, folga.text
    assert _slots(client, slug, sexta) == []

    parcial = block(sabado, "14:00:00", "16:00:00", "Dentista")
    assert parcial.status_code == 201
    for s in _slots(client, slug, sabado):
        minutes = int(s[:2]) * 60 + int(s[3:5])
        assert not (14 * 60 <= minutes < 16 * 60), f"{s} cai no bloqueio"

    # Remover a folga devolve os horários.
    assert client.delete(f"/api/v1/schedule/blocks/{folga.json()['id']}", headers=h).status_code == 204
    assert len(_slots(client, slug, sexta)) > 0
    assert client.delete(f"/api/v1/schedule/blocks/{folga.json()['id']}", headers=h).status_code == 404


def test_validacoes_do_horario() -> None:
    client = TestClient(app)
    _, h = _setup(client)
    assert _put(client, h, _days()[:6]).status_code == 422  # faltou um dia
    assert _put(client, h, _days(**{"1": {"start_time": "18:00:00", "end_time": "08:00:00"}})).status_code == 422
    assert _put(client, h, _days(**{"1": {"break_start": "12:00:00"}})).status_code == 422  # intervalo pela metade
    assert (
        _put(client, h, _days(**{"1": {"break_start": "07:00:00", "break_end": "09:00:00"}})).status_code == 422
    )  # intervalo fora do expediente
    bad = client.post(
        "/api/v1/schedule/blocks",
        json={"starts_at": "2030-01-02T10:00:00Z", "ends_at": "2030-01-02T09:00:00Z"},
        headers=h,
    )
    assert bad.status_code == 422
    naive = client.post(
        "/api/v1/schedule/blocks",
        json={"starts_at": "2030-01-02T10:00:00", "ends_at": "2030-01-02T11:00:00"},
        headers=h,
    )
    assert naive.status_code == 422  # sem fuso: ambíguo (I4)
