"""O cliente da Admin API acha a conta existente além da 1ª página e
diz se o convite criou conta nova ou achou uma que já existia."""

from uuid import uuid4

import httpx
import pytest

from app.core import supabase_admin
from app.core.config import settings
from app.core.supabase_admin import SupabaseAdminClient, SupabaseAdminError


class _Resp:
    def __init__(self, status: int, body: dict | None = None) -> None:
        self.status_code = status
        self._body = body or {}

    def json(self) -> dict:
        return self._body


@pytest.fixture
def client(monkeypatch) -> SupabaseAdminClient:
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "fake-key")
    return SupabaseAdminClient()


def test_conta_nova_volta_existed_false(client, monkeypatch):
    new_id = uuid4()
    monkeypatch.setattr(supabase_admin.httpx, "post", lambda *a, **k: _Resp(200, {"id": str(new_id)}))
    assert client.invite_or_find_user("a@b.com") == (new_id, False)


def test_email_existente_acha_na_segunda_pagina(client, monkeypatch):
    target = uuid4()
    pages = {
        1: [{"id": str(uuid4()), "email": f"x{i}@b.com"} for i in range(1000)],
        2: [{"id": str(target), "email": "Ana@B.com"}],
    }
    seen: list[int] = []

    def _get(url, headers=None, params=None, timeout=None):
        seen.append(params["page"])
        return _Resp(200, {"users": pages.get(params["page"], [])})

    monkeypatch.setattr(supabase_admin.httpx, "post", lambda *a, **k: _Resp(422))
    monkeypatch.setattr(supabase_admin.httpx, "get", _get)

    assert client.invite_or_find_user("ana@b.com") == (target, True)
    assert seen == [1, 2]
    # A API antiga continua devolvendo só o id.
    assert client.invite_user_by_email("ana@b.com") == target


def test_422_sem_conta_encontrada_continua_erro(client, monkeypatch):
    monkeypatch.setattr(supabase_admin.httpx, "post", lambda *a, **k: _Resp(422))
    monkeypatch.setattr(supabase_admin.httpx, "get", lambda *a, **k: _Resp(200, {"users": []}))
    with pytest.raises(SupabaseAdminError, match="422"):
        client.invite_or_find_user("ninguem@b.com")


def test_recovery_chama_recover_com_redirect(client, monkeypatch):
    calls: list[tuple] = []

    def _post(url, headers=None, params=None, json=None, timeout=None):
        calls.append((url, params, json))
        return _Resp(200)

    monkeypatch.setattr(supabase_admin.httpx, "post", _post)
    client.send_password_recovery("a@b.com", redirect_to="https://app")
    assert calls == [(f"{settings.SUPABASE_URL}/auth/v1/recover", {"redirect_to": "https://app"}, {"email": "a@b.com"})]


def test_recovery_erro_de_rede_vira_supabase_admin_error(client, monkeypatch):
    def _boom(*a, **k):
        raise httpx.ConnectError("fora")

    monkeypatch.setattr(supabase_admin.httpx, "post", _boom)
    with pytest.raises(SupabaseAdminError):
        client.send_password_recovery("a@b.com")
