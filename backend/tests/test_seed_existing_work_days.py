"""Migration 0059: quem já existia ao subir a trava do link continua com a mesma grade.

Sem horário salvo, a agenda usava a janela de `financial_settings` nos 7 dias. A
migration grava exatamente isso em `work_days` para as contas existentes, então o
link público não fecha e oferece os mesmos horários de antes, domingo incluído.
"""

import importlib.util
import random
import uuid
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.api.v1 import public_agenda
from app.core.config import settings
from app.db.session import unsafe_session_without_tenant
from app.main import app
from app.models.professional import Professional
from app.models.user import User

pytestmark = pytest.mark.trava_link_sem_horario

_MIGRATION = (
    Path(__file__).resolve().parent.parent
    / "alembic"
    / "versions"
    / "0059_seed_existing_work_days.py"
)


def _seed_sql() -> str:
    spec = importlib.util.spec_from_file_location("seed_work_days_0059", _MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.SEED_SQL


def _como_migration(sql: str, params: dict) -> None:
    """Executa com o usuário das migrations (owner), como o `alembic upgrade` faz."""
    engine = create_engine(settings.DATABASE_URL_MIGRATIONS or settings.DATABASE_URL)
    try:
        with engine.begin() as conn:
            conn.execute(text("SELECT set_config('app.bypass_tenant', 'true', true)"))
            conn.execute(text(sql), params)
    finally:
        engine.dispose()


def _roda_seed(prof_ids: list[uuid.UUID]) -> None:
    """O SQL da migration, restrito às contas do teste (a profissional compartilhada
    da suíte não pode ganhar horário salvo)."""
    sql = _seed_sql() + "\n  AND p.id = ANY(CAST(:ids AS uuid[]))"
    _como_migration(sql, {"ids": [str(i) for i in prof_ids]})


def _nova_profissional(client: TestClient, *, settings: bool = True) -> tuple[uuid.UUID, str, dict]:
    uid = uuid.uuid4()
    email = f"seed-{uid.hex[:10]}@teste.local"
    slug = f"seed-{uid.hex[:10]}"
    with unsafe_session_without_tenant("teste da migration 0059") as s:
        s.add(User(id=uid, name="Profissional Antiga", email=email, role="professional",
                   is_active=True, terms_accepted_at=datetime.now(UTC), terms_version="2026-09-v1"))
        s.flush()
        s.add(Professional(id=uid, user_id=uid, name="Profissional Antiga", slug=slug,
                           timezone="America/Sao_Paulo", is_active=True))
    token = client.post("/dev/login", json={"email": email}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    if settings:
        # Abre a tela de horários: cria financial_settings com o padrão, como no app.
        assert client.get("/api/v1/schedule/hours", headers=headers).status_code == 200
    return uid, slug, headers


def _janela(prof_id: uuid.UUID, inicio: str, fim: str) -> None:
    _como_migration(
        "UPDATE financial_settings SET work_start_time = :a, work_end_time = :b "
        "WHERE professional_id = :p",
        {"a": inicio, "b": fim, "p": str(prof_id)},
    )


def _dias(prof_id: uuid.UUID) -> list[tuple[int, bool, time, time]]:
    engine = create_engine(settings.DATABASE_URL_MIGRATIONS or settings.DATABASE_URL)
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text("SELECT weekday, is_open, start_time, end_time FROM work_days "
                     "WHERE professional_id = :p ORDER BY weekday"),
                {"p": str(prof_id)},
            ).all()
    finally:
        engine.dispose()
    return [tuple(r) for r in rows]


def _domingo_futuro() -> date:
    d = date.today() + timedelta(days=4000 + random.randint(0, 300))
    while d.weekday() != 6:
        d += timedelta(days=1)
    return d


def _slots(client: TestClient, slug: str, dia: date) -> list[str]:
    r = client.get(f"/api/v1/public/agenda/{slug}/slots", params={"date": dia.isoformat()})
    assert r.status_code == 200, r.text
    return r.json()


def test_conta_antiga_mantem_os_mesmos_horarios_no_link(monkeypatch) -> None:
    client = TestClient(app)
    prof_id, slug, _ = _nova_profissional(client)
    domingo, segunda = _domingo_futuro(), _domingo_futuro() + timedelta(days=1)

    # Antes da trava: o que o link oferecia sem horário salvo.
    with monkeypatch.context() as m:
        m.setattr(public_agenda, "public_booking_open", lambda *_: True)
        antes = {d: _slots(client, slug, d) for d in (domingo, segunda)}
    assert antes[domingo], "sem horário salvo o domingo era oferecido"
    # Com a trava e ainda sem a migration: fechado.
    assert client.get(f"/api/v1/public/agenda/{slug}").json()["booking_open"] is False

    _roda_seed([prof_id])

    assert client.get(f"/api/v1/public/agenda/{slug}").json()["booking_open"] is True
    assert {d: _slots(client, slug, d) for d in (domingo, segunda)} == antes
    assert _dias(prof_id) == [(d, True, time(8), time(18)) for d in range(7)]


def test_usa_a_janela_que_a_profissional_configurou() -> None:
    client = TestClient(app)
    prof_id, _, headers = _nova_profissional(client)
    _janela(prof_id, "09:30", "17:00")

    _roda_seed([prof_id])

    assert _dias(prof_id) == [(d, True, time(9, 30), time(17)) for d in range(7)]
    horas = client.get("/api/v1/schedule/hours", headers=headers).json()
    assert horas["configured"] is True


def test_sem_configuracao_financeira_usa_8_as_18() -> None:
    client = TestClient(app)
    prof_id, _, _ = _nova_profissional(client, settings=False)

    _roda_seed([prof_id])

    assert _dias(prof_id) == [(d, True, time(8), time(18)) for d in range(7)]


def test_nao_mexe_em_quem_ja_salvou_e_nao_duplica() -> None:
    client = TestClient(app)
    salvou, _, headers = _nova_profissional(client)
    so_segunda = [
        {"weekday": d, "is_open": d == 0, "start_time": "10:00:00", "end_time": "12:00:00"}
        for d in range(7)
    ]
    assert client.put("/api/v1/schedule/hours", json={"days": so_segunda},
                      headers=headers).status_code == 200
    antes = _dias(salvou)
    sem_horario, _, _ = _nova_profissional(client)

    _roda_seed([salvou, sem_horario])
    _roda_seed([salvou, sem_horario])  # rodar de novo não duplica

    assert _dias(salvou) == antes
    assert len(_dias(sem_horario)) == 7


def test_janela_invalida_nao_grava_nada() -> None:
    client = TestClient(app)
    prof_id, _, _ = _nova_profissional(client)
    _janela(prof_id, "18:00", "18:00")

    _roda_seed([prof_id])

    assert _dias(prof_id) == []
