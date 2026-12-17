"""Agenda sem `to`: todos os atendimentos a partir de `from`, em ordem cronológica.

É a visão padrão da página da agenda ("Todos os próximos"): a profissional abre e
vê quem vem e quando, sem escolher semana ou mês.
"""

import random
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app


def _auth(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _book(client: TestClient, headers: dict, when: datetime, name: str) -> str:
    resp = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": when.isoformat(), "patient_name_hint": name},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_sem_to_traz_tudo_a_partir_de_from_em_ordem() -> None:
    client = TestClient(app)
    h = _auth(client)
    # Bem no futuro (e longe entre si) para não colidir com reservas de outros testes.
    base = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(
        days=random.randint(4000, 9000)
    )
    later = _book(client, h, base + timedelta(days=400), "Todos Depois")
    sooner = _book(client, h, base, "Todos Antes")

    start = (base - timedelta(days=1)).date().isoformat()
    resp = client.get(f"/api/v1/sessions?from={start}", headers=h)
    assert resp.status_code == 200, resp.text
    items = resp.json()
    ids = [i["id"] for i in items]
    # Mais de um ano à frente ainda aparece: não há limite final.
    assert sooner in ids and later in ids
    assert ids.index(sooner) < ids.index(later)
    stamps = [i["scheduled_at"] for i in items]
    assert stamps == sorted(stamps)

    # Com `to`, o período continua respeitado.
    end = (base + timedelta(days=1)).date().isoformat()
    ranged = client.get(f"/api/v1/sessions?from={start}&to={end}", headers=h).json()
    ranged_ids = {i["id"] for i in ranged}
    assert sooner in ranged_ids
    assert later not in ranged_ids


def test_sem_to_nao_traz_o_que_vem_antes_de_from() -> None:
    client = TestClient(app)
    h = _auth(client)
    base = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(
        days=random.randint(10000, 14000)
    )
    before = _book(client, h, base, "Todos Anterior")

    start = (base + timedelta(days=2)).date().isoformat()
    ids = {i["id"] for i in client.get(f"/api/v1/sessions?from={start}", headers=h).json()}
    assert before not in ids


def test_sem_to_na_visao_da_clinica() -> None:
    client = TestClient(app)
    h = _auth(client)
    resp = client.get(
        f"/api/v1/sessions?from={date.today().isoformat()}&scope=clinic", headers=h
    )
    assert resp.status_code == 200, resp.text
    assert isinstance(resp.json(), list)
