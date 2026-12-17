"""Política de cancelamento na página pública: a profissional escreve, a paciente lê."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

SLUG = "dra-test-politica"
URL = "/api/v1/users/me/public-profile"
POLITICA = "Cancelamentos com menos de 24 horas de antecedência não são reembolsados."


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _public(client: TestClient) -> dict:
    resp = client.get(f"/api/v1/public/agenda/{SLUG}")
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_politica_salva_aparece_no_link_publico(client, headers):
    resp = client.patch(
        URL, json={"slug": SLUG, "cancellation_policy": f"  {POLITICA}  "}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["cancellation_policy"] == POLITICA
    assert client.get("/api/v1/users/me", headers=headers).json()["cancellation_policy"] == POLITICA
    assert _public(client)["cancellation_policy"] == POLITICA


def test_ausente_nao_mexe_e_vazio_apaga(client, headers):
    client.patch(URL, json={"slug": SLUG, "cancellation_policy": POLITICA}, headers=headers)
    client.patch(URL, json={"slug": SLUG, "bio": "Outra bio"}, headers=headers)
    assert _public(client)["cancellation_policy"] == POLITICA

    resp = client.patch(URL, json={"cancellation_policy": "   "}, headers=headers)
    assert resp.status_code == 200, resp.text
    assert _public(client)["cancellation_policy"] is None


def test_politica_longa_demais_422(client, headers):
    resp = client.patch(URL, json={"cancellation_policy": "x" * 601}, headers=headers)
    assert resp.status_code == 422
