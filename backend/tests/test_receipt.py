"""RV-04: recibo e cobrança por Pix prontos para o WhatsApp."""

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.money import format_brl
from app.domain.payments.pix import crc16_ccitt
from app.main import app


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _sale(client: TestClient, h: dict, method: str = "PIX", price: str = "1250.50") -> dict:
    m = uuid.uuid4().hex[:8]
    pat = client.post(
        "/api/v1/patients",
        json={"name": f"Maria Souza {m}", "phone": "11987654321", "consent_whatsapp": True},
        headers=h,
    ).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Peeling {m}", "price": price, "estimated_cost": "20.00"},
        headers=h,
    ).json()["id"]
    r = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": method,
            "installments": 1,
        },
        headers={**h, "Idempotency-Key": f"rc-{m}"},
    )
    assert r.status_code in (200, 201), r.text
    return r.json()


def test_format_brl_sem_float() -> None:
    assert format_brl(Decimal("0")) == "R$ 0,00"
    assert format_brl(Decimal("7.5")) == "R$ 7,50"
    assert format_brl(Decimal("1234.5")) == "R$ 1.234,50"
    assert format_brl(Decimal("1000000.00")) == "R$ 1.000.000,00"
    assert format_brl(Decimal("-12.3")) == "-R$ 12,30"


def test_pix_key_valida_normaliza_e_pode_ser_apagada() -> None:
    client = TestClient(app)
    h = _headers(client)
    ok = client.put("/api/v1/users/me/pix", json={"pix_key": "  Fabi@Exemplo.com "}, headers=h)
    assert ok.status_code == 200, ok.text
    assert ok.json()["pix_key"] == "fabi@exemplo.com"
    assert client.get("/api/v1/users/me/pix", headers=h).json()["pix_key"] == "fabi@exemplo.com"

    bad = client.put("/api/v1/users/me/pix", json={"pix_key": "isso nao e chave"}, headers=h)
    assert bad.status_code == 422

    cleared = client.put("/api/v1/users/me/pix", json={"pix_key": ""}, headers=h)
    assert cleared.json()["pix_key"] is None


def test_recibo_pix_traz_cobranca_com_copia_e_cola_quando_ha_chave() -> None:
    client = TestClient(app)
    h = _headers(client)
    assert client.put("/api/v1/users/me/pix", json={"pix_key": "+5587988130231"}, headers=h).status_code == 200
    sale = _sale(client, h)

    r = client.get(f"/api/v1/sales/{sale['id']}/receipt", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["amount"] == "1250.50"  # string, nunca número (I1)
    assert body["pix_configured"] is True
    assert "R$ 1.250,50" in body["receipt_message"]
    assert body["receipt_message"].startswith("Oi Maria!")

    payload = body["pix_payload"]
    assert "5407" + "1250.50" in payload  # tag 54, tamanho 07, "1250.50"
    assert payload[-4:] == f"{crc16_ccitt(payload[:-4].encode()):04X}"
    assert body["charge_message"].endswith(payload)
    assert body["consent_whatsapp"] is True


def test_recibo_sem_chave_pix_ou_outra_forma_nao_gera_copia_e_cola() -> None:
    client = TestClient(app)
    h = _headers(client)
    client.put("/api/v1/users/me/pix", json={"pix_key": ""}, headers=h)

    pix_sem_chave = client.get(f"/api/v1/sales/{_sale(client, h)['id']}/receipt", headers=h).json()
    assert pix_sem_chave["pix_configured"] is False
    assert pix_sem_chave["pix_payload"] is None and pix_sem_chave["charge_message"] is None
    assert "Recibo" in pix_sem_chave["receipt_message"]

    client.put("/api/v1/users/me/pix", json={"pix_key": "a@b.com"}, headers=h)
    cartao = client.get(f"/api/v1/sales/{_sale(client, h, method='DEBIT')['id']}/receipt", headers=h).json()
    assert cartao["pix_payload"] is None, "Pix só para venda paga no Pix"
    assert "Cartão de débito" in cartao["receipt_message"]
    client.put("/api/v1/users/me/pix", json={"pix_key": ""}, headers=h)


def test_recibo_de_outra_venda_inexistente_da_404() -> None:
    client = TestClient(app)
    h = _headers(client)
    assert client.get(f"/api/v1/sales/{uuid.uuid4()}/receipt", headers=h).status_code == 404
