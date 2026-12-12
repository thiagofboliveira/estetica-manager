"""Identidade na página pública: Instagram, endereço e nome da clínica (RP-01/RP-02)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

SLUG = "dra-test-identidade"
URL = "/api/v1/users/me/public-profile"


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


def test_instagram_e_endereco_salvos_e_publicos(client, headers):
    resp = client.patch(
        URL,
        json={
            "slug": SLUG,
            "instagram_handle": " @dra.camila_estetica ",
            "address": "  Rua das Flores, 100 - Moema  ",
        },
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["instagram_handle"] == "dra.camila_estetica"
    assert resp.json()["address"] == "Rua das Flores, 100 - Moema"
    assert client.get("/api/v1/users/me", headers=headers).json()["address"]

    pub = _public(client)
    assert pub["instagram_handle"] == "dra.camila_estetica"
    assert pub["address"] == "Rua das Flores, 100 - Moema"
    assert pub["clinic_name"]  # nome da clínica, não da plataforma


def test_ausente_nao_mexe_e_vazio_apaga(client, headers):
    client.patch(
        URL,
        json={"slug": SLUG, "instagram_handle": "camila", "address": "Rua A"},
        headers=headers,
    )
    client.patch(URL, json={"slug": SLUG}, headers=headers)
    pub = _public(client)
    assert pub["instagram_handle"] == "camila"
    assert pub["address"] == "Rua A"

    resp = client.patch(
        URL, json={"instagram_handle": None, "address": "  "}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    pub = _public(client)
    assert pub["instagram_handle"] is None
    assert pub["address"] is None


@pytest.mark.parametrize(
    "handle",
    ["a b", "camila/../x", "javascript:alert(1)", "x" * 31, "cami<la>", "@", "çamila"],
)
def test_instagram_invalido_422(client, headers, handle):
    resp = client.patch(URL, json={"instagram_handle": handle}, headers=headers)
    assert resp.status_code == 422, resp.text


def test_endereco_longo_demais_422(client, headers):
    resp = client.patch(URL, json={"address": "x" * 201}, headers=headers)
    assert resp.status_code == 422


def test_rota_publica_nao_vaza_campo_privado(client, headers):
    client.patch(URL, json={"slug": SLUG}, headers=headers)
    pub = _public(client)
    for private in ("pix_key", "phone", "user_id", "id", "clinic_id", "email"):
        assert private not in pub
