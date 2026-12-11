"""N2 (revisão de 11/12): quem agenda pelo link público vira cliente na lista de Pacientes.

O relatório viu "Pacientes" vazio numa clínica que já recebia reservas pelo link. Aqui o
fluxo é provado de ponta a ponta no Postgres: reserva pública -> a pessoa está em /patients,
com telefone e consentimento, ligada à reserva; e agendar de novo com o mesmo telefone
(em outro formato) não duplica.
"""

import random
import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app
from tests.test_public_booking_concurrency import _setup_public_agenda

SP = ZoneInfo("America/Sao_Paulo")


def _at(day: date, slot: str) -> str:
    t = datetime.strptime(slot, "%H:%M").time()
    return datetime.combine(day, t).replace(tzinfo=SP).astimezone(UTC).isoformat()


def _public_booking(client: TestClient, slug: str, procedure_id: str, when: str, name: str, phone: str, consent: bool):
    return client.post(
        f"/api/v1/public/agenda/{slug}/bookings",
        json={
            "procedure_id": procedure_id,
            "scheduled_at": when,
            "patient_name": name,
            "patient_phone": phone,
            "patient_consent_whatsapp": consent,
        },
    )


def test_quem_agenda_pelo_link_aparece_em_pacientes_sem_duplicar() -> None:
    client = TestClient(app)
    slug = f"dra-link-{random.randint(10000, 99999)}"
    h, procedure_id, _ = _setup_public_agenda(client, slug)
    day = date.today() + timedelta(days=13000 + random.randint(0, 300))
    slots = client.get(f"/api/v1/public/agenda/{slug}/slots", params={"date": day.isoformat()}).json()

    unique = uuid.uuid4().hex[:6]
    name = f"Cliente Link {unique}"
    digits = f"8798{random.randint(1000000, 9999999)}"

    first = _public_booking(client, slug, procedure_id, _at(day, slots[0]), name, digits, consent=True)
    assert first.status_code == 201, first.text

    found = client.get("/api/v1/patients", params={"search": unique}, headers=h)
    assert found.status_code == 200, found.text
    items = found.json()["items"]
    assert len(items) == 1, "a pessoa que agendou pelo link deve estar em Pacientes"
    patient = items[0]
    assert patient["name"] == name
    assert patient["phone"] == f"+55{digits}"  # guardado em E.164
    assert patient["consent_whatsapp"] is True

    booking = client.get("/api/v1/bookings", params={"from": day.isoformat(), "to": day.isoformat()}, headers=h).json()
    assert any(b["patient_id"] == patient["id"] for b in booking), "a reserva fica ligada ao cadastro"

    # Mesmo telefone em outro formato: reaproveita a cliente, não cria outra.
    again = _public_booking(
        client, slug, procedure_id, _at(day, slots[2]), name, f"+55 ({digits[:2]}) {digits[2:7]}-{digits[7:]}", consent=True
    )
    assert again.status_code == 201, again.text
    assert client.get("/api/v1/patients", params={"search": unique}, headers=h).json()["total_count"] == 1
