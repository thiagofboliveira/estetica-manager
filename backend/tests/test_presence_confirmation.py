"""PV-01 — a paciente confirma a presença pelo link do lembrete.

Duas camadas: o link assinado (puro, sem banco) e o fluxo inteiro contra o
Postgres real (venda → sessão amanhã → lembrete com link → paciente confirma).
"""

import uuid
from datetime import datetime, timedelta
from urllib.parse import unquote
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.core import signed_links
from app.core.config import settings
from app.main import app

PROF = uuid.UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "LINK_SIGNING_SECRET", "segredo-de-teste-pv01")


class TestLinkAssinado:
    def test_ida_e_volta(self, secret: None) -> None:
        entity = uuid.uuid4()
        token = signed_links.sign("S", PROF, entity)
        assert token is not None
        assert len(token) <= 70  # cabe numa linha do WhatsApp sem parecer golpe
        target = signed_links.verify(token)
        assert target == signed_links.LinkTarget("S", PROF, entity)

    def test_adulterar_o_id_invalida(self, secret: None) -> None:
        token = signed_links.sign("S", PROF, uuid.uuid4())
        payload, sig = token.split(".")
        forged = signed_links._b64(b"S" + PROF.bytes + uuid.uuid4().bytes)
        assert signed_links.verify(f"{forged}.{sig}") is None
        assert signed_links.verify(payload) is None
        assert signed_links.verify("lixo.lixo") is None
        assert signed_links.verify("") is None

    def test_outro_segredo_nao_aceita(self, secret: None, monkeypatch: pytest.MonkeyPatch) -> None:
        token = signed_links.sign("B", PROF, uuid.uuid4())
        monkeypatch.setattr(settings, "LINK_SIGNING_SECRET", "outro-segredo")
        assert signed_links.verify(token) is None

    def test_producao_sem_segredo_falha_fechada(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(settings, "LINK_SIGNING_SECRET", None)
        monkeypatch.setattr(settings, "ENV", "production")
        assert signed_links.sign("S", PROF, uuid.uuid4()) is None
        assert signed_links.verify("qualquer.coisa") is None


integration = pytest.mark.skipif(
    not settings.DEV_AUTH_SECRET, reason="requer DEV_AUTH_SECRET + Postgres real"
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/dev/login")
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _session_tomorrow(client: TestClient, headers: dict[str, str], consent: bool = True) -> str:
    marker = uuid.uuid4().hex[:8]
    patient = client.post(
        "/api/v1/patients",
        json={"name": f"Ana Confirma {marker}", "phone": "11987654321", "consent_whatsapp": consent},
        headers=headers,
    )
    assert patient.status_code == 201, patient.text
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Limpeza PV {marker}", "price": "280.00", "estimated_cost": "30.00"},
        headers=headers,
    )
    assert proc.status_code == 201, proc.text
    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": patient.json()["id"],
            "type": "SINGLE",
            "items": [{"procedure_id": proc.json()["id"], "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers={**headers, "Idempotency-Key": f"pv01-{marker}"},
    )
    assert sale.status_code in (200, 201), sale.text
    session_id = sale.json()["sessions"][0]["id"]
    # Horário único por teste: dois atendimentos no mesmo horário geram um aviso
    # de conflito no cabeçalho X-Warnings, fora do que este teste verifica.
    # "Amanhã" no fuso da profissional do seed (I4): em UTC, entre 21h e 0h de
    # São Paulo o dia já virou e a sessão cairia depois de amanhã.
    tz = ZoneInfo("America/Sao_Paulo")
    day = (datetime.now(tz) + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow = day + timedelta(hours=9, minutes=int(marker, 16) % 600)
    moved = client.patch(
        f"/api/v1/sessions/{session_id}",
        json={"scheduled_at": tomorrow.isoformat()},
        headers=headers,
    )
    assert moved.status_code == 200, moved.text
    return session_id


@integration
class TestFluxoCompleto:
    def test_lembrete_traz_link_e_paciente_confirma(
        self, client: TestClient, headers: dict[str, str], secret: None
    ) -> None:
        session_id = _session_tomorrow(client, headers)

        pending = client.get("/api/v1/sessions/unconfirmed", headers=headers).json()
        item = next(i for i in pending if i["session_id"] == session_id)
        message = unquote(item["whatsapp_link"])
        assert "/confirmar/" in message
        token = message.split("/confirmar/")[1].split()[0]

        view = client.get(f"/api/v1/public/confirmations/{token}")
        assert view.status_code == 200, view.text
        assert view.json()["state"] == "PENDING"
        assert view.json()["patient_first_name"] == "Ana"
        assert "phone" not in view.json() or view.json().get("patient_phone") is None

        done = client.post(f"/api/v1/public/confirmations/{token}")
        assert done.status_code == 200, done.text
        assert done.json()["state"] == "CONFIRMED"

        again = client.post(f"/api/v1/public/confirmations/{token}")
        assert again.status_code == 200
        assert again.json()["state"] == "CONFIRMED"

        after = client.get("/api/v1/sessions/unconfirmed", headers=headers).json()
        item = next((i for i in after if i["session_id"] == session_id), None)
        assert item is None or item["confirmed_at"] is not None

    def test_confirmacao_da_profissional_e_marcada_como_dela(
        self, client: TestClient, headers: dict[str, str]
    ) -> None:
        from app.db.session import tenant_session
        from app.models.session import Session

        session_id = _session_tomorrow(client, headers)
        assert client.post(f"/api/v1/sessions/{session_id}/confirm", headers=headers).status_code == 200
        with tenant_session(PROF) as db:
            assert db.get(Session, uuid.UUID(session_id)).confirmed_via == "PROFESSIONAL"

    def test_sessao_concluida_nao_pode_mais_ser_confirmada(
        self, client: TestClient, headers: dict[str, str], secret: None
    ) -> None:
        session_id = _session_tomorrow(client, headers)
        token = signed_links.sign("S", PROF, uuid.UUID(session_id))
        client.patch(f"/api/v1/sessions/{session_id}", json={"status": "COMPLETED"}, headers=headers)

        assert client.get(f"/api/v1/public/confirmations/{token}").json()["state"] == "UNAVAILABLE"
        assert client.post(f"/api/v1/public/confirmations/{token}").status_code == 409

    def test_token_de_outro_tenant_nao_encontra_nada(
        self, client: TestClient, headers: dict[str, str], secret: None
    ) -> None:
        """Assinado para outra profissional: a sessão existe, mas fora daquele tenant."""
        session_id = _session_tomorrow(client, headers)
        alheio = signed_links.sign("S", uuid.uuid4(), uuid.UUID(session_id))
        assert client.get(f"/api/v1/public/confirmations/{alheio}").status_code == 404
        assert client.post(f"/api/v1/public/confirmations/{alheio}").status_code == 404

    def test_token_adulterado_404(self, client: TestClient, secret: None) -> None:
        assert client.get("/api/v1/public/confirmations/abc.def").status_code == 404
