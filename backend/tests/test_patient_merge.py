"""RC-03: clientes duplicadas — aviso por telefone, lista de duplicadas e mesclagem com histórico."""

import random
import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _phone() -> str:
    return f"119{random.randint(10000000, 99999999)}"


def _patient(client: TestClient, h: dict, name: str, phone: str, **extra) -> dict:
    r = client.post("/api/v1/patients", json={"name": name, "phone": phone, **extra}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _sale(client: TestClient, h: dict, patient_id: str) -> dict:
    m = uuid.uuid4().hex[:8]
    proc = client.post(
        "/api/v1/procedures", json={"name": f"Proc {m}", "price": "100.00", "estimated_cost": "10.00"}, headers=h
    ).json()["id"]
    r = client.post(
        "/api/v1/sales",
        json={
            "patient_id": patient_id,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers={**h, "Idempotency-Key": f"mg-{m}"},
    )
    assert r.status_code in (200, 201), r.text
    return r.json()


def _group(client: TestClient, h: dict, phone_digits: str) -> dict | None:
    groups = client.get("/api/v1/patients/duplicates", headers=h).json()
    return next((g for g in groups if g["phone"].endswith(phone_digits)), None)


def test_duas_cadastros_com_o_mesmo_telefone_aparecem_como_duplicadas_e_avisam_ao_cadastrar() -> None:
    client = TestClient(app)
    h = _headers(client)
    phone = _phone()
    a = _patient(client, h, f"Ana Dup {phone}", phone)
    assert _group(client, h, phone) is None, "uma só cadastro não é duplicada"

    # O aviso ao cadastrar: já existe cliente com este telefone (só avisa, nunca bloqueia).
    warn = client.get("/api/v1/patients/by-phone", params={"phone": f"({phone[:2]}) {phone[2:7]}-{phone[7:]}"}, headers=h)
    assert warn.status_code == 200 and [m["id"] for m in warn.json()] == [a["id"]]

    b = _patient(client, h, f"Ana Duplicada {phone}", phone)  # criar de novo NÃO é bloqueado
    group = _group(client, h, phone)
    assert group is not None
    assert {p["id"] for p in group["patients"]} == {a["id"], b["id"]}


def test_mesclar_move_o_historico_e_desativa_a_duplicada() -> None:
    client = TestClient(app)
    h = _headers(client)
    phone = _phone()
    primary = _patient(client, h, f"Principal {phone}", phone)
    dup = _patient(client, h, f"Duplicada {phone}", phone, email="dup@exemplo.com", notes="Prefere manhã")
    sale = _sale(client, h, dup["id"])
    booking = client.post(
        "/api/v1/bookings",
        json={
            "scheduled_at": (datetime.now(UTC) + timedelta(days=16000 + uuid.uuid4().int % 300)).isoformat(),
            "patient_id": dup["id"],
        },
        headers=h,
    ).json()

    merged = client.post(f"/api/v1/patients/{primary['id']}/merge", json={"duplicate_id": dup["id"]}, headers=h)
    assert merged.status_code == 200, merged.text
    body = merged.json()
    assert body["moved"]["vendas"] == 1 and body["moved"]["reservas"] == 1

    # O histórico agora é da principal.
    assert client.get(f"/api/v1/sales/{sale['id']}", headers=h).json()["patient_id"] == primary["id"]
    pending = {b["id"]: b for b in client.get("/api/v1/bookings/pending", headers=h).json()}
    assert pending[booking["id"]]["patient_id"] == primary["id"]

    # Dados que faltavam na principal vieram da duplicada; as notas não se perdem.
    assert body["patient"]["email"] == "dup@exemplo.com"
    assert "Prefere manhã" in (body["patient"]["notes"] or "")

    # A duplicada some das buscas por telefone e deixa de ser "duplicada".
    gone = client.get(f"/api/v1/patients/{dup['id']}", headers=h).json()
    assert gone["is_active"] is False and gone["phone"] is None
    assert _group(client, h, phone) is None
    matches = client.get("/api/v1/patients/by-phone", params={"phone": phone}, headers=h).json()
    assert [m["id"] for m in matches] == [primary["id"]]


def test_mesclar_nunca_concede_consentimento_e_respeita_o_opt_out() -> None:
    client = TestClient(app)
    h = _headers(client)
    phone = _phone()
    primary = _patient(client, h, f"Sem Consent {phone}", phone, consent_whatsapp=False)
    dup = _patient(client, h, f"Com Consent {phone}", phone, consent_whatsapp=True)
    merged = client.post(f"/api/v1/patients/{primary['id']}/merge", json={"duplicate_id": dup["id"]}, headers=h).json()
    assert merged["patient"]["consent_whatsapp"] is False, "a mesclagem não pode conceder consentimento"

    phone2 = _phone()
    p2 = _patient(client, h, f"Consentiu {phone2}", phone2, consent_whatsapp=True)
    d2 = _patient(client, h, f"Pediu Sair {phone2}", phone2, consent_whatsapp=True)
    assert client.post(f"/api/v1/patients/{d2['id']}/opt-out", headers=h).status_code == 200
    m2 = client.post(f"/api/v1/patients/{p2['id']}/merge", json={"duplicate_id": d2["id"]}, headers=h).json()
    assert m2["patient"]["consent_whatsapp"] is False, "quem pediu para sair em qualquer ficha não recebe mais"


def test_mesclagens_recusadas() -> None:
    client = TestClient(app)
    h = _headers(client)
    phone = _phone()
    a = _patient(client, h, f"A {phone}", phone)
    b = _patient(client, h, f"B {phone}", phone)

    same = client.post(f"/api/v1/patients/{a['id']}/merge", json={"duplicate_id": a["id"]}, headers=h)
    assert same.status_code == 422
    unknown = client.post(f"/api/v1/patients/{a['id']}/merge", json={"duplicate_id": str(uuid.uuid4())}, headers=h)
    assert unknown.status_code == 404
    assert client.post(f"/api/v1/patients/{uuid.uuid4()}/merge", json={"duplicate_id": b["id"]}, headers=h).status_code == 404

    # Anonimizada (LGPD) não entra em mesclagem.
    assert client.post(f"/api/v1/patients/{b['id']}/anonymize", headers=h).status_code == 200
    anon = client.post(f"/api/v1/patients/{a['id']}/merge", json={"duplicate_id": b["id"]}, headers=h)
    assert anon.status_code == 422
