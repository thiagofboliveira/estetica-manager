"""Portfólio na página pública: experiência, formação, região e avaliações (0043)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.main import app

SLUG = "dra-test-portfolio"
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


def test_portfolio_aparece_na_pagina_publica(client, headers):
    resp = client.patch(
        URL,
        json={
            "slug": SLUG,
            "practicing_since": 2016,
            "credentials": "  Biomedicina — UNIP\nPós em Estética Avançada  ",
            "service_area": " Moema, São Paulo ",
            "reviews_url": "https://g.page/r/abc123/review",
        },
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["practicing_since"] == 2016

    pub = _public(client)
    assert pub["practicing_since"] == 2016
    assert pub["credentials"] == "Biomedicina — UNIP\nPós em Estética Avançada"
    assert pub["service_area"] == "Moema, São Paulo"
    assert pub["reviews_url"] == "https://g.page/r/abc123/review"


def test_campo_ausente_nao_apaga_e_vazio_apaga(client, headers):
    client.patch(
        URL,
        json={"slug": SLUG, "practicing_since": 2016, "credentials": "Biomedicina"},
        headers=headers,
    )
    # Só o slug: o portfólio fica como estava.
    client.patch(URL, json={"slug": SLUG}, headers=headers)
    pub = _public(client)
    assert pub["practicing_since"] == 2016
    assert pub["credentials"] == "Biomedicina"

    # null e "" apagam a seção.
    resp = client.patch(
        URL, json={"practicing_since": None, "credentials": "   "}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    pub = _public(client)
    assert pub["practicing_since"] is None
    assert pub["credentials"] is None


@pytest.mark.parametrize(
    "url",
    ["javascript:alert(1)", "http://g.page/r/abc", "data:text/html,oi", "https://"],
)
def test_link_de_avaliacoes_so_aceita_https(client, headers, url):
    resp = client.patch(URL, json={"reviews_url": url}, headers=headers)
    assert resp.status_code == 422
    assert "https://" in resp.text


def test_ano_no_futuro_e_recusado(client, headers):
    ano = datetime.now(UTC).year + 1
    resp = client.patch(URL, json={"practicing_since": ano}, headers=headers)
    assert resp.status_code == 422
