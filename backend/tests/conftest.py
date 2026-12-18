"""Banco efêmero para a suíte (CR-25).

Antes, a suíte gravava no Postgres de dev sem limpar (milhares de pacientes
acumulados). Agora, por padrão, cada execução recria `estetica_test` no mesmo
servidor, aplica `alembic upgrade head` e semeia só o necessário.

- Roda ANTES de qualquer import de `app`, porque `settings` lê o ambiente na
  importação.
- `TEST_USE_DEV_DB=1` volta ao comportamento antigo (usa o banco do `.env`).
- Nunca toca o banco de dev: o nome do banco de teste é fixo e distinto.
"""

import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
# Configurável só para rodar suítes em paralelo (uma por cópia de trabalho). O padrão é o do CI.
TEST_DB = os.environ.get("TEST_DB_NAME", "estetica_test")

# Dados mínimos que o /dev/login e os testes de integração assumem existir.
_SEED = """
INSERT INTO clinics (id, name, plan, is_active, created_at, updated_at)
VALUES ('00000000-0000-0000-0000-0000000000c1', 'Clínica Zero (teste)', 'standard',
        true, now(), now());
INSERT INTO users (id, name, email, is_active, role, is_superuser, clinic_id,
                   terms_accepted_at, terms_version, created_at, updated_at)
VALUES ('00000000-0000-0000-0000-000000000001', 'Cliente Zero', 'cliente.zero@dev.local',
        true, 'admin', true, '00000000-0000-0000-0000-0000000000c1',
        now(), '2026-09-v1', now(), now());
INSERT INTO professionals (id, user_id, name, timezone, is_active, clinic_id,
                           slug, weekly_summary_enabled, weekly_summary_token, created_at, updated_at)
VALUES ('00000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000000001',
        'Dra. Camila Vasconcelos', 'America/Sao_Paulo', true,
        '00000000-0000-0000-0000-0000000000c1', 'dra-teste', false, 'tokenteste0000000000000000000001', now(), now());
"""


def _load_dotenv_values() -> dict[str, str]:
    values: dict[str, str] = {}
    env_file = BACKEND / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, _, v = line.partition("=")
                values[k.strip()] = v.strip().strip("'\"")
    return values


def _bootstrap_ephemeral_db() -> None:
    import psycopg2
    from sqlalchemy.engine import make_url

    base = {**_load_dotenv_values(), **os.environ}
    admin_url = make_url(base["DATABASE_URL_MIGRATIONS"].replace("+psycopg2", ""))
    if admin_url.database == TEST_DB:  # já apontando para o efêmero (reentrada)
        return
    app_url = make_url(base["DATABASE_URL"])

    def connect(db: str):
        c = psycopg2.connect(
            host=admin_url.host, port=admin_url.port, user=admin_url.username,
            password=admin_url.password, dbname=db,
        )
        c.autocommit = True
        return c

    admin = connect("postgres")
    with admin.cursor() as cur:
        cur.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')
        cur.execute(f'CREATE DATABASE "{TEST_DB}"')
    admin.close()

    test_admin_url = admin_url.set(database=TEST_DB)
    test_app_url = app_url.set(database=TEST_DB)
    env = {
        **os.environ,
        "DATABASE_URL": test_app_url.render_as_string(hide_password=False),
        "DATABASE_URL_MIGRATIONS": test_admin_url.set(
            drivername="postgresql+psycopg2"
        ).render_as_string(hide_password=False),
    }
    migrated = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND, env=env, capture_output=True, text=True,
    )
    if migrated.returncode != 0:
        raise RuntimeError(f"alembic upgrade falhou no banco de teste:\n{migrated.stderr}")

    seed = connect(TEST_DB)
    with seed.cursor() as cur:
        cur.execute(_SEED)
    seed.close()

    os.environ["DATABASE_URL"] = env["DATABASE_URL"]
    os.environ["DATABASE_URL_MIGRATIONS"] = env["DATABASE_URL_MIGRATIONS"]


if os.environ.get("TEST_USE_DEV_DB") != "1":
    _bootstrap_ephemeral_db()


# --- Base hermética (REV-08) ------------------------------------------------
# O seed acima já cria a clínica, o usuário e o professional fixos. Esta
# fixture cobre o modo TEST_USE_DEV_DB=1 (banco de dev que pode não tê-los):
# é idempotente e não faz nada se o usuário-base já existir.

import uuid  # noqa: E402
from datetime import UTC, datetime  # noqa: E402

import pytest  # noqa: E402

from app.core.config import settings  # noqa: E402

BASELINE_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
BASELINE_CLINIC_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c1")
_OLD = datetime(2000, 1, 1, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _limpa_limitadores_publicos() -> None:
    """Os limitadores da agenda pública são em memória, por IP e por processo: todo TestClient
    chega do mesmo IP, então a suíte inteira divide o teto de 20 reservas por hora e um teste
    novo passa a falhar com 429 conforme os anteriores consomem a cota (dependia da ordem).
    Nenhum teste verifica esse teto; limpar antes de cada um deixa a suíte independente."""
    from app.api.v1 import public_agenda

    public_agenda._booking_rate_limiter._calls.clear()
    public_agenda._query_rate_limiter._calls.clear()
    public_agenda._question_rate_limiter._calls.clear()
    public_agenda._assistant_event_rate_limiter._calls.clear()
    public_agenda._question_per_professional_limiter._calls.clear()
    public_agenda._assistant_event_per_professional_limiter._calls.clear()


@pytest.fixture(autouse=True)
def _agenda_publica_aberta(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """O link público só abre depois que a profissional salva o horário. A profissional de
    teste é compartilhada e o horário dela muda conforme a ordem dos testes, então a suíte
    trata o link como aberto. Os testes da trava em si usam o marcador
    `trava_link_sem_horario`, que mantém a regra real."""
    if request.node.get_closest_marker("trava_link_sem_horario"):
        return
    from app.api.v1 import public_agenda

    monkeypatch.setattr(public_agenda, "public_booking_open", lambda *_: True)


@pytest.fixture(scope="session", autouse=True)
def baseline_dev_tenant() -> None:
    if settings.ENV != "development" or not settings.DEV_AUTH_SECRET:
        return

    from sqlalchemy.exc import OperationalError

    from app.db.session import unsafe_session_without_tenant
    from app.models.clinic import Clinic
    from app.models.professional import Professional
    from app.models.user import User

    try:
        with unsafe_session_without_tenant("seed baseline dev tenant") as session:
            if session.get(User, BASELINE_ID) is not None:
                return
            session.add(
                Clinic(id=BASELINE_CLINIC_ID, name="Clínica Base de Testes", created_at=_OLD)
            )
            session.flush()
            session.add(
                User(
                    id=BASELINE_ID,
                    clinic_id=BASELINE_CLINIC_ID,
                    name="Admin Base de Testes",
                    email="base-testes@example.com",
                    role="superadmin",
                    is_superuser=True,
                    is_active=True,
                    created_at=_OLD,
                )
            )
            session.flush()
            session.add(
                Professional(
                    id=BASELINE_ID,
                    user_id=BASELINE_ID,
                    clinic_id=BASELINE_CLINIC_ID,
                    name="Admin Base de Testes",
                    slug="base-testes-0001",
                    timezone="America/Sao_Paulo",
                    is_active=True,
                )
            )
            session.commit()
    except OperationalError:
        # Sem banco: os testes de integração se auto-ignoram/falham por si.
        return
