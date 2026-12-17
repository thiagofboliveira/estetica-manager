"""O link público fica fechado até a profissional salvar o horário de funcionamento.

Antes, sem horário salvo, a grade caía na janela padrão em todos os dias, domingo
incluído, e a paciente podia marcar num dia em que a profissional não atende.
"""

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

pytestmark = pytest.mark.trava_link_sem_horario

SP = ZoneInfo("America/Sao_Paulo")


def _apaga_horario(prof_id: UUID) -> None:
    with tenant_session(prof_id) as session:
        WorkDayRepository(session, prof_id).delete_all()


@pytest.fixture
def agenda_sem_horario():
    """A profissional de teste é compartilhada: guarda o horário dela, apaga para o teste
    e devolve como estava ao final."""
    client = TestClient(app)
    slug = f"dra-sem-horario-{random.randint(10000, 99999)}"
    headers, procedure_id, prof_id = _setup_public_agenda(client, slug)
    antes = client.get("/api/v1/schedule/hours", headers=headers).json()
    _apaga_horario(prof_id)
    yield client, slug, headers, procedure_id
    if antes["configured"]:
        client.put("/api/v1/schedule/hours", json={"days": antes["days"]}, headers=headers)
    else:
        _apaga_horario(prof_id)


def _domingo_futuro() -> date:
    d = date.today() + timedelta(days=4000 + random.randint(0, 300))
    while d.weekday() != 6:
        d += timedelta(days=1)
    return d


def _abre_todos_os_dias(client: TestClient, headers: dict) -> None:
    days = [
        {"weekday": d, "is_open": True, "start_time": "08:00:00", "end_time": "18:00:00"}
        for d in range(7)
    ]
    r = client.put("/api/v1/schedule/hours", json={"days": days}, headers=headers)
    assert r.status_code == 200, r.text


def test_sem_horario_o_link_mostra_perfil_mas_nao_oferece_horarios(agenda_sem_horario) -> None:
    client, slug, _, _ = agenda_sem_horario

    perfil = client.get(f"/api/v1/public/agenda/{slug}")
    assert perfil.status_code == 200, perfil.text
    assert perfil.json()["booking_open"] is False

    slots = client.get(
        f"/api/v1/public/agenda/{slug}/slots", params={"date": _domingo_futuro().isoformat()}
    )
    assert slots.status_code == 200
    assert slots.json() == []


def test_sem_horario_o_link_recusa_reserva(agenda_sem_horario) -> None:
    client, slug, _, procedure_id = agenda_sem_horario
    quando = datetime.combine(_domingo_futuro(), datetime.min.time().replace(hour=10))
    r = client.post(
        f"/api/v1/public/agenda/{slug}/bookings",
        json={
            "procedure_id": procedure_id,
            "scheduled_at": quando.replace(tzinfo=SP).astimezone(UTC).isoformat(),
            "patient_name": "Paciente Domingo",
            "patient_phone": "11977776666",
        },
    )
    assert r.status_code == 409, r.text
    assert "ainda não está aberta" in r.json()["detail"]


def test_ao_salvar_o_horario_o_link_abre(agenda_sem_horario) -> None:
    client, slug, headers, _ = agenda_sem_horario
    _abre_todos_os_dias(client, headers)

    assert client.get(f"/api/v1/public/agenda/{slug}").json()["booking_open"] is True
    slots = client.get(
        f"/api/v1/public/agenda/{slug}/slots", params={"date": _domingo_futuro().isoformat()}
    )
    assert len(slots.json()) >= 2


def test_horario_sugerido_vem_com_domingo_fechado(agenda_sem_horario) -> None:
    client, _, headers, _ = agenda_sem_horario
    hours = client.get("/api/v1/schedule/hours", headers=headers).json()
    assert hours["configured"] is False
    abertos = {d["weekday"]: d["is_open"] for d in hours["days"]}
    assert abertos[6] is False
    assert all(abertos[d] for d in range(6))
