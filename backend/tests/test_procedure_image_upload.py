"""Foto do procedimento enviada pela plataforma (data URL), além do link."""

import base64
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.procedure import MAX_UPLOADED_IMAGE_CHARS

URL = "/api/v1/procedures"
PHOTO = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"x" * 60_000).decode()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create(client, headers, image_url):
    return client.post(
        URL,
        json={
            "name": f"Foto teste {uuid.uuid4().hex[:6]}",
            "price": "150.00",
            "estimated_cost": "30.00",
            "image_url": image_url,
        },
        headers=headers,
    )


def _cleanup(client, headers, proc_id):
    client.delete(f"{URL}/{proc_id}", headers=headers)


def test_foto_enviada_maior_que_500_caracteres_e_salva_e_devolvida(client, headers):
    assert len(PHOTO) > 500
    resp = _create(client, headers, PHOTO)
    assert resp.status_code == 201, resp.text
    proc = resp.json()
    try:
        assert proc["image_url"] == PHOTO
        got = client.get(f"{URL}/{proc['id']}", headers=headers).json()
        assert got["image_url"] == PHOTO
    finally:
        _cleanup(client, headers, proc["id"])


def test_link_continua_funcionando(client, headers):
    resp = _create(client, headers, "https://exemplo.com/foto.jpg")
    assert resp.status_code == 201, resp.text
    _cleanup(client, headers, resp.json()["id"])


@pytest.mark.parametrize(
    "bad",
    [
        "https://exemplo.com/" + "a" * 500,  # link longo demais
        "data:text/html;base64,PHNjcmlwdD4=",  # não é imagem
        "data:image/svg+xml;base64,PHN2Zz4=",  # SVG pode carregar script
        "data:image/jpeg;base64," + "A" * MAX_UPLOADED_IMAGE_CHARS,  # grande demais
    ],
)
def test_foto_invalida_422(client, headers, bad):
    assert _create(client, headers, bad).status_code == 422
