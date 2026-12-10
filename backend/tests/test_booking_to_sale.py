"""RV-01: reserva convertida em venda continua na agenda, no mesmo horário.

Antes, o booking virava CONVERTED e a sessão nascia SCHEDULED sem data: o
atendimento sumia da agenda justamente quando a profissional ia cobrar.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app

SP = ZoneInfo("America/Sao_Paulo")


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _agenda(client: TestClient, h: dict[str, str], day: date) -> list[dict]:
    r = client.get("/api/v1/sessions", params={"from": day.isoformat(), "to": day.isoformat()}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def _setup(client: TestClient, h: dict[str, str]) -> tuple[str, str]:
    m = uuid.uuid4().hex[:8]
    pat = client.post(
        "/api/v1/patients", json={"name": f"Conv {m}", "phone": "11987654321"}, headers=h
    ).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Proc Conv {m}", "price": "200.00", "estimated_cost": "20.00"},
        headers=h,
    ).json()["id"]
    return pat, proc


def test_reserva_convertida_em_venda_segue_na_agenda_no_mesmo_horario() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    day = date.today() + timedelta(days=4000 + uuid.uuid4().int % 500)
    when = datetime.combine(day, datetime.min.time()).replace(hour=15, tzinfo=SP).astimezone(UTC)

    booking = client.post(
        "/api/v1/bookings",
        json={
            "scheduled_at": when.isoformat(),
            "patient_id": pat,
            "procedure_id": proc,
            "modality": "REMOTE",
        },
        headers=h,
    )
    assert booking.status_code == 201, booking.text
    bid = booking.json()["id"]
    assert bid in {i["id"] for i in _agenda(client, h, day)}

    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
            "booking_id": bid,
        },
        headers={**h, "Idempotency-Key": f"conv-{uuid.uuid4().hex}"},
    )
    assert sale.status_code in (200, 201), sale.text
    session = sale.json()["sessions"][0]

    items = _agenda(client, h, day)
    assert bid not in {i["id"] for i in items}, "a reserva virou venda; não é mais reserva"
    mine = [i for i in items if i["id"] == session["id"]]
    assert mine, "o atendimento sumiu da agenda ao ser cobrado"
    assert mine[0]["type"] == "SESSION"
    assert mine[0]["status"] == "SCHEDULED"
    assert datetime.fromisoformat(mine[0]["scheduled_at"]) == when
    assert mine[0]["modality"] == "REMOTE"  # herda da reserva, não do padrão do procedimento


def test_concluir_e_cobrar_reserva_que_ja_passou() -> None:
    """Fluxo do botão: a venda herda o horário (passado), o atendimento aparece em
    "sem desfecho" até ser concluído, e concluir tira ele da lista."""
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    when = datetime.now(UTC) - timedelta(hours=4)

    booking = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": when.isoformat(), "patient_id": pat, "procedure_id": proc},
        headers=h,
    )
    assert booking.status_code == 201, booking.text

    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
            "booking_id": booking.json()["id"],
        },
        headers={**h, "Idempotency-Key": f"cc-{uuid.uuid4().hex}"},
    )
    assert sale.status_code in (200, 201), sale.text
    sid = sale.json()["sessions"][0]["id"]
    assert sale.json()["sessions"][0]["scheduled_at"] is not None

    waiting = client.get("/api/v1/sessions/awaiting-outcome", headers=h).json()
    assert sid in {i["id"] for i in waiting}, "o atendimento passado deve cobrar o desfecho"

    done = client.patch(f"/api/v1/sessions/{sid}", json={"status": "COMPLETED"}, headers=h)
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "COMPLETED"
    after = client.get("/api/v1/sessions/awaiting-outcome", headers=h).json()
    assert sid not in {i["id"] for i in after}
