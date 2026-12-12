"""RC-02: o alerta clínico aparece no item da agenda, antes de atender."""

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app

SP = ZoneInfo("America/Sao_Paulo")


def test_item_da_agenda_traz_o_alerta_clinico_da_anamnese() -> None:
    client = TestClient(app)
    h = {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}
    m = uuid.uuid4().hex[:8]
    patient = client.post(
        "/api/v1/patients", json={"name": f"Alerta {m}", "phone": "11987654321"}, headers=h
    ).json()
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Proc Alerta {m}", "price": "150.00", "estimated_cost": "15.00"},
        headers=h,
    ).json()["id"]

    # Ficha preenchida pela paciente, com resposta que dispara alerta de risco.
    token = client.post(
        "/api/v1/anamnesis/submissions/token",
        params={"patient_id": patient["id"], "patient_name": patient["name"]},
        headers=h,
    ).json()["public_token"]
    questions = client.get(f"/api/v1/public/anamnesis/{token}").json()["questions"]
    risk = next(q for q in questions if q["is_risk_alert"])
    answers = {q["id"]: "não" for q in questions}
    answers[risk["id"]] = "yes"
    for q in questions:
        if q["field_type"] in ("text", "long_text"):
            answers[q["id"]] = "Limpeza"
    sent = client.post(
        f"/api/v1/public/anamnesis/{token}",
        json={
            "patient_name": patient["name"],
            "answers": answers,
            "signature_name": "Paciente",
            "signature_image": "data:image/png;base64,x",
            "tcle_accepted": True,
        },
    )
    assert sent.status_code == 200, sent.text

    # Atendimento agendado para ela.
    day = date.today() + timedelta(days=5800 + uuid.uuid4().int % 400)
    when = datetime.combine(day, datetime.min.time()).replace(hour=10, tzinfo=SP).astimezone(UTC)
    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": patient["id"],
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers={**h, "Idempotency-Key": f"risk-{m}"},
    )
    sid = sale.json()["sessions"][0]["id"]
    client.patch(f"/api/v1/sessions/{sid}", json={"scheduled_at": when.isoformat()}, headers=h)

    items = client.get(
        "/api/v1/sessions", params={"from": day.isoformat(), "to": day.isoformat()}, headers=h
    ).json()
    mine = next(i for i in items if i["id"] == sid)
    assert mine["risk_alerts"], "o alerta clínico deve chegar ao item da agenda"
    assert any(a.endswith(": Sim") for a in mine["risk_alerts"])

    # Quem não tem ficha com risco não ganha alerta.
    other = client.post(
        "/api/v1/bookings",
        json={"scheduled_at": (when + timedelta(hours=3)).isoformat(), "patient_name_hint": "Sem Ficha"},
        headers=h,
    ).json()["id"]
    items = client.get(
        "/api/v1/sessions", params={"from": day.isoformat(), "to": day.isoformat()}, headers=h
    ).json()
    assert next(i for i in items if i["id"] == other)["risk_alerts"] == []
    # Ficha preenchida libera "Ver anamnese"; sem ficha, o botão leva a preencher.
    assert mine["has_anamnesis"] is True
    assert next(i for i in items if i["id"] == other)["has_anamnesis"] is False

    # Atendimento futuro traz a mensagem de confirmação com o dia dito por extenso.
    assert "Confirme sua presença" in mine["confirmation_message"] or "Posso confirmar" in (
        mine["confirmation_message"]
    )
    assert f"({day.day:02d}/{day.month:02d}) às 10:00" in mine["confirmation_message"]

    # Depois de confirmado, vira lembrete (não pede confirmação de novo).
    assert client.post(f"/api/v1/sessions/{sid}/confirm", headers=h).status_code == 200
    items = client.get(
        "/api/v1/sessions", params={"from": day.isoformat(), "to": day.isoformat()}, headers=h
    ).json()
    reminder = next(i for i in items if i["id"] == sid)["confirmation_message"]
    assert reminder.startswith("Oi Alerta! 😊 Passando para lembrar")
    assert "Confirme" not in reminder
