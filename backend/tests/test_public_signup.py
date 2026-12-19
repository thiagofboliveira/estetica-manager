"""B-02: cadastro público com teste grátis, provado no Postgres.

O Supabase Auth é falso aqui (mesmo padrão de test_super_admin.py); o
resto é real: rota, sessão sem tenant, RLS das tabelas de plataforma e o
BillingService que abre o teste de 30 dias.
"""

import threading
import uuid
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.api import deps
from app.api.deps import SystemDbSession, get_signup_service
from app.core.config import settings
from app.core.rate_limit import InMemoryRateLimiter
from app.main import app
from app.repositories.clinic import ClinicRepository
from app.repositories.coupon_repository import CouponRepository
from app.repositories.plan_repository import PlanRepository
from app.repositories.subscription_repository import SubscriptionRepository
from app.repositories.terms_acceptance import TermsAcceptanceRepository
from app.repositories.user import UserRepository
from app.services.billing_service import BillingService
from app.services.signup_service import SignupService

pytestmark = pytest.mark.skipif(
    not settings.DATABASE_URL_MIGRATIONS, reason="requer Postgres real"
)


class _FakeSupabaseAdmin:
    """Imita o invite real: e-mail repetido devolve o MESMO id (HTTP 422
    em app/core/supabase_admin.py), que é o caso perigoso do duplo clique."""

    def __init__(self) -> None:
        self.ids: dict[str, UUID] = {}
        self.invited: list[str] = []
        self.deleted: list[UUID] = []
        self.recovery_sent: list[str] = []
        self._lock = threading.Lock()

    def invite_or_find_user(self, email: str, redirect_to: str | None = None) -> tuple[UUID, bool]:
        with self._lock:
            self.invited.append(email)
            existed = email in self.ids
            return self.ids.setdefault(email, uuid4()), existed

    def send_password_recovery(self, email: str, redirect_to: str | None = None) -> None:
        self.recovery_sent.append(email)

    def delete_user(self, user_id: UUID) -> None:
        self.deleted.append(user_id)


@pytest.fixture
def fake_admin(monkeypatch):
    fake = _FakeSupabaseAdmin()

    def _svc(session: SystemDbSession) -> SignupService:
        return SignupService(
            user_repo=UserRepository(session),
            session=session,
            supabase_admin=fake,
            terms_repo=TermsAcceptanceRepository(session),
        )

    app.dependency_overrides[get_signup_service] = _svc
    monkeypatch.setattr(
        deps, "_signup_rate_limiter", InMemoryRateLimiter(max_calls=50, window=timedelta(hours=1))
    )
    yield fake
    app.dependency_overrides.pop(get_signup_service, None)


@pytest.fixture
def owner_engine():
    engine = create_engine(settings.DATABASE_URL_MIGRATIONS)
    yield engine
    engine.dispose()


def _payload(addr: str, **extra) -> dict:
    body = {
        "name": "Ana  Souza",
        "clinic_name": "Estética Ana",
        "email": addr,
        "phone": "(31) 98765-4321",
        "accepted_terms": True,
    }
    body.update(extra)
    return body


def _email() -> str:
    return f"signup-{uuid.uuid4().hex[:10]}@example.com"


def test_cadastro_cria_clinica_admin_profissional_e_teste_gratis(fake_admin, owner_engine):
    email = _email()
    resp = TestClient(app).post("/api/v1/public/signup", json=_payload(email.upper()))

    assert resp.status_code == 202, resp.text
    assert resp.json() == {"status": "invite_sent", "email": email}
    assert fake_admin.invited == [email]
    user_id = fake_admin.ids[email]

    with owner_engine.connect() as conn:
        user = conn.execute(
            text("SELECT role, clinic_id, name, terms_version, terms_accepted_at FROM users WHERE id = :id"),
            {"id": user_id},
        ).one()
        assert user.role == "admin"
        assert user.name == "Ana Souza"
        assert user.terms_accepted_at is not None
        clinic = conn.execute(
            text("SELECT name, phone, email, free_pass FROM clinics WHERE id = :id"),
            {"id": user.clinic_id},
        ).one()
        assert (clinic.name, clinic.phone, clinic.email) == ("Estética Ana", "+5531987654321", email)
        assert clinic.free_pass is False
        prof = conn.execute(
            text("SELECT clinic_id, slug FROM professionals WHERE id = :id"), {"id": user_id}
        ).one()
        assert prof.clinic_id == user.clinic_id
        assert prof.slug.startswith("ana-souza-")
        n_terms = conn.execute(
            text("SELECT count(*) FROM terms_acceptances WHERE user_id = :id"), {"id": user_id}
        ).scalar_one()
        assert n_terms == 1

    # O teste grátis abre sem pagamento: a assinatura nasce em TRIALING.
    from sqlalchemy.orm import Session

    with Session(owner_engine) as session:
        status_out = BillingService(
            subscription_repo=SubscriptionRepository(session),
            coupon_repo=CouponRepository(session),
            clinic_repo=ClinicRepository(session),
            plan_repo=PlanRepository(session),
        ).get_status(user.clinic_id)
        session.rollback()
    assert status_out.status == "TRIALING"
    assert status_out.is_subscription_active is True
    assert status_out.days_left_in_trial >= 29


def test_email_ja_cadastrado_responde_igual_e_nao_cria_nada(fake_admin, owner_engine):
    client = TestClient(app)
    email = _email()
    assert client.post("/api/v1/public/signup", json=_payload(email)).status_code == 202

    again = client.post("/api/v1/public/signup", json=_payload(email, clinic_name="Outra"))
    assert again.status_code == 202
    assert again.json() == {"status": "invite_sent", "email": email}
    # O segundo pedido nem chega a convidar.
    assert fake_admin.invited == [email]
    with owner_engine.connect() as conn:
        n = conn.execute(
            text("SELECT count(*) FROM clinics WHERE email = :e"), {"e": email}
        ).scalar_one()
    assert n == 1


def test_duplo_clique_simultaneo_cria_uma_clinica_e_nao_apaga_a_conta(fake_admin, owner_engine):
    email = _email()
    results: list[int] = []

    def _go() -> None:
        results.append(TestClient(app).post("/api/v1/public/signup", json=_payload(email)).status_code)

    threads = [threading.Thread(target=_go) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results == [202, 202, 202]
    # Nenhum "desfazer" apagou a conta criada pelo primeiro pedido.
    assert fake_admin.deleted == []
    with owner_engine.connect() as conn:
        n = conn.execute(
            text("SELECT count(*) FROM clinics WHERE email = :e"), {"e": email}
        ).scalar_one()
        u = conn.execute(
            text("SELECT count(*) FROM users WHERE email = :e"), {"e": email}
        ).scalar_one()
    assert (n, u) == (1, 1)


@pytest.mark.parametrize(
    "override, campo",
    [
        ({"accepted_terms": False}, "accepted_terms"),
        ({"email": "nao-e-email"}, "email"),
        ({"name": ""}, "name"),
        ({"senha": "123"}, "senha"),  # InputSchema extra="forbid"
    ],
)
def test_validacao_de_entrada(fake_admin, override, campo):
    resp = TestClient(app).post("/api/v1/public/signup", json=_payload(_email(), **override))
    assert resp.status_code == 422
    assert campo in resp.text
    assert fake_admin.invited == []


def test_whatsapp_invalido_da_400_sem_convidar(fake_admin):
    resp = TestClient(app).post("/api/v1/public/signup", json=_payload(_email(), phone="1234"))
    assert resp.status_code == 400
    assert "WhatsApp" in resp.json()["detail"]
    assert fake_admin.invited == []


def test_falha_depois_do_convite_desfaz_no_supabase(fake_admin, monkeypatch):
    def _boom(self, **kwargs):
        raise RuntimeError("falha simulada ao gravar o aceite")

    monkeypatch.setattr(TermsAcceptanceRepository, "record_acceptance", _boom)
    email = _email()
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.post("/api/v1/public/signup", json=_payload(email))
    assert resp.status_code == 500
    assert fake_admin.deleted == [fake_admin.ids[email]]


def test_rate_limit_por_ip(fake_admin, monkeypatch):
    monkeypatch.setattr(
        deps, "_signup_rate_limiter", InMemoryRateLimiter(max_calls=2, window=timedelta(hours=1))
    )
    client = TestClient(app)
    codes = [client.post("/api/v1/public/signup", json=_payload(_email())).status_code for _ in range(3)]
    assert codes == [202, 202, 429]


def test_email_que_ja_existe_no_supabase_recebe_email_de_senha(fake_admin, owner_engine):
    """Conta órfã no Supabase (sem usuário aqui): o convite não sai (HTTP
    422), então o cadastro manda o e-mail de criar senha no lugar."""
    email = _email()
    orphan_id = uuid4()
    fake_admin.ids[email] = orphan_id

    resp = TestClient(app).post("/api/v1/public/signup", json=_payload(email))

    assert resp.status_code == 202
    assert fake_admin.recovery_sent == [email]
    with owner_engine.connect() as conn:
        role = conn.execute(
            text("SELECT role FROM users WHERE id = :id"), {"id": orphan_id}
        ).scalar_one()
    assert role == "admin"


def test_conta_nova_nao_manda_email_de_senha(fake_admin):
    email = _email()
    assert TestClient(app).post("/api/v1/public/signup", json=_payload(email)).status_code == 202
    assert fake_admin.recovery_sent == []


def test_falha_nao_apaga_conta_que_ja_existia_no_supabase(fake_admin, monkeypatch):
    def _boom(self, **kwargs):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(TermsAcceptanceRepository, "record_acceptance", _boom)
    email = _email()
    fake_admin.ids[email] = uuid4()
    resp = TestClient(app, raise_server_exceptions=False).post(
        "/api/v1/public/signup", json=_payload(email)
    )
    assert resp.status_code == 500
    assert fake_admin.deleted == []


def test_cadastro_grava_a_origem_da_campanha(fake_admin, owner_engine):
    email = _email()
    attribution = {
        "utm_source": "instagram",
        "utm_medium": "social",
        "utm_campaign": "bio",
        "referrer": "l.instagram.com",
        "landing_path": "/",
    }
    resp = TestClient(app).post(
        "/api/v1/public/signup", json=_payload(email, attribution=attribution)
    )
    assert resp.status_code == 202, resp.text

    with owner_engine.connect() as conn:
        saved = conn.execute(
            text(
                "SELECT c.signup_attribution FROM clinics c "
                "JOIN users u ON u.clinic_id = c.id WHERE u.id = :id"
            ),
            {"id": fake_admin.ids[email]},
        ).scalar_one()
    assert saved == attribution


def test_cadastro_sem_origem_fica_nulo(fake_admin, owner_engine):
    email = _email()
    resp = TestClient(app).post(
        "/api/v1/public/signup", json=_payload(email, attribution={"utm_source": ""})
    )
    assert resp.status_code == 202, resp.text
    with owner_engine.connect() as conn:
        saved = conn.execute(
            text(
                "SELECT c.signup_attribution FROM clinics c "
                "JOIN users u ON u.clinic_id = c.id WHERE u.id = :id"
            ),
            {"id": fake_admin.ids[email]},
        ).scalar_one()
    assert saved is None


def test_origem_rejeita_chave_desconhecida(fake_admin):
    resp = TestClient(app).post(
        "/api/v1/public/signup",
        json=_payload(_email(), attribution={"utm_source": "x", "professional_id": "y"}),
    )
    assert resp.status_code == 422
