"""Web Push: inscrição isolada por tenant, idempotente, e envio que não derruba o fluxo."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from pywebpush import WebPushException

from app.core.config import get_settings
from app.main import app
from app.services import push_service

SUB = {"endpoint": "https://push.example.test/abc", "keys": {"p256dh": "k1", "auth": "a1"}}


def _auth(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def test_public_key_exige_vapid_configurado(monkeypatch) -> None:
    client = TestClient(app)
    h = _auth(client)
    s = get_settings()
    monkeypatch.setattr(s, "VAPID_PUBLIC_KEY", None)
    assert client.get("/api/v1/push/public-key", headers=h).status_code == 503
    monkeypatch.setattr(s, "VAPID_PUBLIC_KEY", "pub")
    monkeypatch.setattr(s, "VAPID_PRIVATE_KEY", "priv")
    monkeypatch.setattr(s, "VAPID_SUBJECT", "mailto:a@b.c")
    r = client.get("/api/v1/push/public-key", headers=h)
    assert r.status_code == 200 and r.json() == {"public_key": "pub"}


def test_subscribe_idempotente_e_unsubscribe() -> None:
    client = TestClient(app)
    h = _auth(client)
    for _ in range(2):
        assert client.post("/api/v1/push/subscribe", json=SUB, headers=h).status_code == 204
    assert (
        client.post(
            "/api/v1/push/unsubscribe", json={"endpoint": SUB["endpoint"]}, headers=h
        ).status_code
        == 204
    )


def test_push_exige_autenticacao() -> None:
    client = TestClient(app)
    assert client.post("/api/v1/push/subscribe", json=SUB).status_code in (401, 403)


def test_send_remove_inscricao_expirada_e_tolera_falha(monkeypatch) -> None:
    class Resp:
        status_code = 410
        headers: dict = {}
        text = ""

    sub = push_service.PushSubscription(endpoint="e", p256dh="p", auth="a")
    with patch.object(
        push_service, "webpush", side_effect=WebPushException("gone", response=Resp())
    ):
        assert push_service._send(sub, "{}") is False
    with patch.object(push_service, "webpush", side_effect=RuntimeError("boom")):
        assert push_service._send(sub, "{}") is True  # erro nosso/transitório: mantém


def test_notify_new_booking_envia_para_inscritos(monkeypatch) -> None:
    client = TestClient(app)
    h = _auth(client)
    pid = client.get("/api/v1/users/me", headers=h).json()["id"]
    s = get_settings()
    monkeypatch.setattr(s, "VAPID_PUBLIC_KEY", "pub")
    monkeypatch.setattr(s, "VAPID_PRIVATE_KEY", "priv")
    monkeypatch.setattr(s, "VAPID_SUBJECT", "mailto:a@b.c")
    sub = {**SUB, "endpoint": "https://push.example.test/notify"}
    assert client.post("/api/v1/push/subscribe", json=sub, headers=h).status_code == 204

    from uuid import UUID

    sent: list[str] = []
    with patch.object(push_service, "webpush", side_effect=lambda **kw: sent.append(kw["data"])):
        push_service.notify_new_booking(
            UUID(pid), "Maria", "Limpeza de pele", datetime.now(UTC) + timedelta(days=1)
        )
    assert any("Maria" in d and "Novo agendamento" in d for d in sent)
    client.post("/api/v1/push/unsubscribe", json={"endpoint": sub["endpoint"]}, headers=h)
