"""Foto de perfil enviada pelo navegador (data URL) em vez de link (0044)."""

import base64

import pytest
from fastapi.testclient import TestClient

from app.main import app

SLUG = "dra-test-avatar"
URL = "/api/v1/users/me/public-profile"
# PNG 1x1 válido
_PNG = base64.b64encode(
    bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000d49444154789c6360000002000001e221bc330000000049454e44ae426082"
    )
).decode()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _public_avatar(client: TestClient) -> str | None:
    resp = client.get(f"/api/v1/public/agenda/{SLUG}")
    assert resp.status_code == 200, resp.text
    return resp.json()["avatar_url"]


def test_foto_enviada_aparece_na_pagina_publica_e_pode_ser_removida(client, headers):
    data_url = f"data:image/png;base64,{_PNG}"
    resp = client.patch(URL, json={"slug": SLUG, "avatar_url": data_url}, headers=headers)
    assert resp.status_code == 200, resp.text
    assert _public_avatar(client) == data_url

    # "" apaga (é o que o botão Remover envia)
    resp = client.patch(URL, json={"avatar_url": ""}, headers=headers)
    assert resp.status_code == 200, resp.text
    assert _public_avatar(client) is None


def test_link_https_continua_valendo(client, headers):
    url = "https://exemplo.com/foto.jpg"
    resp = client.patch(URL, json={"slug": SLUG, "avatar_url": url}, headers=headers)
    assert resp.status_code == 200, resp.text
    assert _public_avatar(client) == url


@pytest.mark.parametrize(
    "bad",
    [
        "data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=",  # svg pode carregar script
        "data:text/html;base64,PGgxPmE8L2gxPg==",
        "javascript:alert(1)",
        "http://exemplo.com/foto.jpg",
        "data:image/png;base64,###não-é-base64###",
    ],
)
def test_avatar_inseguro_e_recusado(client, headers, bad):
    resp = client.patch(URL, json={"slug": SLUG, "avatar_url": bad}, headers=headers)
    assert resp.status_code == 422, resp.text


def test_imagem_gigante_e_recusada(client, headers):
    huge = "data:image/png;base64," + "A" * 200_001
    resp = client.patch(URL, json={"slug": SLUG, "avatar_url": huge}, headers=headers)
    assert resp.status_code == 422, resp.text
