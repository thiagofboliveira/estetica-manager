"""RB-03: o que a agenda interna mostra ocupado a página pública não pode oferecer.

O relatório de UX viu horários "livres" no link público que a agenda interna
exibia como ocupados. Aqui o teste decide: reserva interna e sessão vendida em
um horário nunca aparecem na lista pública do mesmo dia.
"""

import random
import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app
from tests.test_public_booking_concurrency import _setup_public_agenda

SP = ZoneInfo("America/Sao_Paulo")


def _utc(day: date, hhmm: str) -> str:
    t = datetime.strptime(hhmm, "%H:%M").time()
    return datetime.combine(day, t).replace(tzinfo=SP).astimezone(UTC).isoformat()


def _public_slots(client: TestClient, slug: str, day: date) -> list[str]:
    r = client.get(f"/api/v1/public/agenda/{slug}/slots", params={"date": day.isoformat()})
    assert r.status_code == 200, r.text
    return r.json()


def test_reserva_interna_some_dos_horarios_publicos() -> None:
    client = TestClient(app)
    slug = f"dra-consistencia-{random.randint(10000, 99999)}"
    headers, _, _ = _setup_public_agenda(client, slug)
    day = date.today() + timedelta(days=1500 + random.randint(1, 800))

    before = _public_slots(client, slug, day)
    assert len(before) >= 2
    taken = before[1]

    r = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": _utc(day, taken), "patient_name_hint": "Reserva Interna"},
        headers=headers,
    )
    assert r.status_code == 201, r.text

    after = _public_slots(client, slug, day)
    assert taken not in after, "horário já reservado na agenda interna foi oferecido ao público"


def test_sessao_agendada_some_dos_horarios_publicos() -> None:
    client = TestClient(app)
    slug = f"dra-consistencia-{random.randint(10000, 99999)}"
    headers, procedure_id, _ = _setup_public_agenda(client, slug)
    day = date.today() + timedelta(days=2400 + random.randint(1, 800))
    before = _public_slots(client, slug, day)
    taken = before[2]

    m = uuid.uuid4().hex[:8]
    pat = client.post(
        "/api/v1/patients", json={"name": f"Cons {m}", "phone": "11987654321"}, headers=headers
    )
    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat.json()["id"],
            "type": "SINGLE",
            "items": [{"procedure_id": procedure_id, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers={**headers, "Idempotency-Key": f"cons-{m}"},
    )
    assert sale.status_code in (200, 201), sale.text
    sid = sale.json()["sessions"][0]["id"]
    r = client.patch(
        f"/api/v1/sessions/{sid}", json={"scheduled_at": _utc(day, taken)}, headers=headers
    )
    assert r.status_code == 200, r.text

    assert taken not in _public_slots(client, slug, day)
