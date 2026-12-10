"""Correções do code review da branch feat/backlog-analise-ux."""

import random
import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app
from tests.test_public_booking_concurrency import _setup_public_agenda

SP = ZoneInfo("America/Sao_Paulo")


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _patient_and_procedure(client: TestClient, h: dict) -> tuple[str, str]:
    m = uuid.uuid4().hex[:8]
    pat = client.post("/api/v1/patients", json={"name": f"Rev {m}", "phone": "11987654321"}, headers=h).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Proc Rev {m}", "price": "100.00", "estimated_cost": "10.00"},
        headers=h,
    ).json()["id"]
    return pat, proc


def _sale_body(pat: str, proc: str, booking_id: str | None = None) -> dict:
    body = {
        "patient_id": pat,
        "type": "SINGLE",
        "items": [{"procedure_id": proc, "quantity": 1}],
        "payment_method": "PIX",
        "installments": 1,
    }
    if booking_id:
        body["booking_id"] = booking_id
    return body


def _new_booking(client: TestClient, h: dict, pat: str, proc: str) -> str:
    when = datetime.now(UTC) + timedelta(days=12000 + uuid.uuid4().int % 500)
    r = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": when.isoformat(), "patient_id": pat, "procedure_id": proc},
        headers=h,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_reserva_cancelada_ou_ja_convertida_nao_vira_venda() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _patient_and_procedure(client, h)

    # Cancelada: um link antigo de "cobrar" não pode ressuscitá-la na agenda.
    cancelled = _new_booking(client, h, pat, proc)
    assert client.patch(f"/api/v1/bookings/{cancelled}", json={"status": "CANCELLED"}, headers=h).status_code == 200
    r = client.post(
        "/api/v1/sales",
        json=_sale_body(pat, proc, cancelled),
        headers={**h, "Idempotency-Key": f"rv-{uuid.uuid4().hex}"},
    )
    assert r.status_code == 409, r.text

    # Já convertida: a segunda venda não duplica a sessão no mesmo horário.
    booking = _new_booking(client, h, pat, proc)
    first = client.post(
        "/api/v1/sales", json=_sale_body(pat, proc, booking), headers={**h, "Idempotency-Key": f"rv-{uuid.uuid4().hex}"}
    )
    assert first.status_code in (200, 201), first.text
    second = client.post(
        "/api/v1/sales", json=_sale_body(pat, proc, booking), headers={**h, "Idempotency-Key": f"rv-{uuid.uuid4().hex}"}
    )
    assert second.status_code == 409, second.text


def test_remarcar_pelo_link_da_paciente_zera_a_confirmacao() -> None:
    client = TestClient(app)
    slug = f"dra-rev-{random.randint(10000, 99999)}"
    h, procedure_id, _ = _setup_public_agenda(client, slug)
    day = date.today() + timedelta(days=12600 + random.randint(0, 300))
    slots = client.get(f"/api/v1/public/agenda/{slug}/slots", params={"date": day.isoformat()}).json()
    assert len(slots) >= 3

    def at(slot: str) -> str:
        t = datetime.strptime(slot, "%H:%M").time()
        return datetime.combine(day, t).replace(tzinfo=SP).astimezone(UTC).isoformat()

    created = client.post(
        f"/api/v1/public/agenda/{slug}/bookings",
        json={
            "procedure_id": procedure_id,
            "scheduled_at": at(slots[0]),
            "patient_name": "Paciente Remarca",
            "patient_phone": f"1198{random.randint(1000000, 9999999)}",
        },
    )
    assert created.status_code == 201, created.text
    bid, token = created.json()["id"], created.json()["management_token"]
    assert client.post(f"/api/v1/bookings/{bid}/confirm", headers=h).json()["confirmed_at"] is not None

    moved = client.patch(
        f"/api/v1/public/bookings/{bid}/reschedule", params={"token": token}, json={"scheduled_at": at(slots[2])}
    )
    assert moved.status_code == 200, moved.text
    listed = client.get(
        "/api/v1/bookings", params={"from": day.isoformat(), "to": day.isoformat()}, headers=h
    ).json()
    mine = next(b for b in listed if b["id"] == bid)
    assert mine["confirmed_at"] is None, "a confirmação valia para o horário antigo"


def test_recibo_de_venda_cancelada_e_recusado() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _patient_and_procedure(client, h)
    client.put("/api/v1/users/me/pix", json={"pix_key": "a@b.com"}, headers=h)
    sale = client.post(
        "/api/v1/sales", json=_sale_body(pat, proc), headers={**h, "Idempotency-Key": f"rv-{uuid.uuid4().hex}"}
    ).json()
    assert client.get(f"/api/v1/sales/{sale['id']}/receipt", headers=h).status_code == 200
    assert client.post(f"/api/v1/sales/{sale['id']}/cancel", headers=h).status_code == 200
    cancelled = client.get(f"/api/v1/sales/{sale['id']}/receipt", headers=h)
    assert cancelled.status_code == 409, "venda cancelada não pode gerar cobrança Pix"
    client.put("/api/v1/users/me/pix", json={"pix_key": ""}, headers=h)


def test_despesa_com_valor_acima_do_limite_da_coluna_da_422_e_nao_500() -> None:
    client = TestClient(app)
    h = _headers(client)
    r = client.post(
        "/api/v1/variable-expenses",
        json={"spent_on": date.today().isoformat(), "amount": "99999999999", "label": "Absurdo"},
        headers=h,
    )
    assert r.status_code == 422, r.text
