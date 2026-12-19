"""Nome de procedimento tem limite: texto longo vai na descrição.

Um nome de 3.000 caracteres já quebrou a página pública de agendamento.
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _body(name: str) -> dict[str, str]:
    return {"name": name, "type": "SERVICE", "price": "100.00", "estimated_cost": "10.00"}


def test_nome_de_120_caracteres_e_aceito(client: TestClient, headers: dict[str, str]) -> None:
    name = ("A" * 114) + uuid.uuid4().hex[:6]
    r = client.post("/api/v1/procedures", json=_body(name), headers=headers)
    assert r.status_code == 201, r.text


def test_nome_acima_de_120_caracteres_e_recusado(client: TestClient, headers: dict[str, str]) -> None:
    r = client.post("/api/v1/procedures", json=_body("A" * 121), headers=headers)
    assert r.status_code == 422, r.text
