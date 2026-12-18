"""Reagendar uma pendência "sem desfecho" e avisar a paciente pelo WhatsApp.

A profissional contou que boa parte das pendências era atendimento remarcado
por conversa. Depois de remarcar, a agenda devolve a mensagem pronta com o dia
novo e o link de confirmação.
"""

import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.domain.messaging.templates import build_reschedule_message
from app.main import app
from tests.test_cancel_appointment import _headers, _scheduled_session


def test_modelo_da_mensagem_de_remarcacao() -> None:
    msg = build_reschedule_message("Ana Paula", "Limpeza", "14:30", "amanhã", "https://x/confirmar/t")
    assert "remarcada para amanhã às 14:30" in msg
    assert msg.endswith("Confirme sua presença por aqui: https://x/confirmar/t 💜")
    assert "Pode confirmar" in build_reschedule_message("Ana", "Limpeza", "14:30", "hoje")


def test_reagendar_pendencia_sai_da_lista_e_gera_a_mensagem() -> None:
    client = TestClient(app)
    h = _headers(client)
    sid = _scheduled_session(client, h, datetime.now(UTC) - timedelta(hours=5))
    waiting = client.get("/api/v1/sessions/awaiting-outcome", headers=h).json()
    assert sid in {i["id"] for i in waiting}

    # Amanhã às 15h no fuso dela.
    tz = ZoneInfo("America/Sao_Paulo")
    tomorrow = (datetime.now(tz) + timedelta(days=1)).replace(hour=15, minute=0, second=0, microsecond=0)
    r = client.patch(f"/api/v1/sessions/{sid}", json={"scheduled_at": tomorrow.isoformat()}, headers=h)
    assert r.status_code == 200, r.text

    after = client.get("/api/v1/sessions/awaiting-outcome", headers=h).json()
    assert sid not in {i["id"] for i in after}

    msg = client.get(f"/api/v1/sessions/{sid}/reschedule-message", headers=h)
    assert msg.status_code == 200, msg.text
    text = msg.json()["message"]
    assert "remarcada para amanhã às 15:00" in text
    assert "Proc Cancela" in text


def test_mensagem_de_atendimento_inexistente_404() -> None:
    client = TestClient(app)
    r = client.get(f"/api/v1/sessions/{uuid.uuid4()}/reschedule-message", headers=_headers(client))
    assert r.status_code == 404


def test_mensagem_de_atendimento_cancelado_404() -> None:
    client = TestClient(app)
    h = _headers(client)
    sid = _scheduled_session(client, h, datetime.now(UTC) + timedelta(days=2))
    assert client.patch(f"/api/v1/sessions/{sid}", json={"status": "CANCELLED"}, headers=h).status_code == 200
    assert client.get(f"/api/v1/sessions/{sid}/reschedule-message", headers=h).status_code == 404
