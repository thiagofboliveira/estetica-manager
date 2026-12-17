"""A conta da plataforma (Super Admin) nunca faz parte de clínica, e uma pessoa
tem um login só.

Regressão do que apareceu em produção: a conta de Super Admin estava na clínica
real como profissional, com link público aceitando agendamento e contando no
"Consolidado"; e a mesma pessoa tinha dois usuários (um admin, um profissional).
"""

from contextlib import contextmanager
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import _db, get_current_professional_id, get_user_service
from app.api.v1 import public_agenda
from app.main import app
from app.models.clinic import Clinic
from app.models.professional import Professional
from app.models.user import User
from app.repositories.clinic import ClinicRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.user import UserRepository
from app.services.user_service import UserService

ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Local = sessionmaker(bind=ENGINE, autoflush=False, expire_on_commit=False)


class _FakeSupabaseAdmin:
    def invite_user_by_email(self, email: str, redirect_to: str | None = None):
        return uuid4()

    def delete_user(self, user_id) -> None:
        pass


def _person(db, clinic_id, name, email, role, *, slug=None, user_active=True):
    user_id = uuid4()
    db.add(
        User(
            id=user_id,
            clinic_id=clinic_id,
            name=name,
            email=email,
            role=role,
            is_superuser=role == "superadmin",
            is_active=user_active,
        )
    )
    db.flush()
    db.add(
        Professional(
            id=user_id,
            user_id=user_id,
            clinic_id=clinic_id,
            name=name,
            slug=slug,
            timezone="America/Sao_Paulo",
            is_active=True,
        )
    )
    db.flush()
    return user_id


@pytest.fixture
def ctx():
    for t in (Clinic, User, Professional):
        t.__table__.create(bind=ENGINE, checkfirst=True)
    db = Local()
    clinic = Clinic(id=uuid4(), name="Clínica Real")
    db.add(clinic)
    db.flush()
    # Situação de produção: a conta da plataforma ficou ligada à clínica real.
    platform = _person(
        db,
        clinic.id,
        "Plataforma Lumina",
        "plataforma@x.com",
        "superadmin",
        slug="plataforma-lumina",
    )
    admin = _person(
        db, clinic.id, "Fabiana", "fabiana@x.com", "admin", slug="dr-fabiana"
    )
    gone = _person(
        db,
        clinic.id,
        "Ex-funcionária",
        "ex@x.com",
        "professional",
        slug="ex-funcionaria",
        user_active=False,
    )
    db.commit()
    yield db, clinic, platform, admin, gone
    app.dependency_overrides.clear()
    db.close()
    for t in (Professional, User, Clinic):
        t.__table__.drop(bind=ENGINE, checkfirst=True)


def test_equipe_da_clinica_nao_inclui_a_conta_da_plataforma(ctx):
    db, clinic, platform, admin, gone = ctx

    team = UserRepository(db).list_by_clinic(clinic.id)
    assert platform not in [u.id for u in team]
    assert admin in [u.id for u in team]

    # Usuários da clínica no painel: a ex-funcionária ainda conta (login inativo
    # continua listado na equipe), a conta da plataforma não.
    assert ClinicRepository(db).count_users(clinic.id) == 2


def test_consolidado_conta_so_quem_atende(ctx):
    db, clinic, platform, admin, gone = ctx

    ids = [p.id for p in ProfessionalRepository(db, admin).list_by_clinic(clinic.id)]

    assert ids == [admin]  # sem a plataforma e sem login inativado


def test_link_publico_da_conta_da_plataforma_nao_existe(ctx, monkeypatch):
    db, *_ = ctx

    @contextmanager
    def _same_session(_reason):
        yield db

    monkeypatch.setattr(public_agenda, "unsafe_session_without_tenant", _same_session)

    assert public_agenda._resolve_slug("dr-fabiana")[3] == "dr-fabiana"
    for slug in ("plataforma-lumina", "ex-funcionaria"):
        with pytest.raises(HTTPException) as exc:
            public_agenda._resolve_slug(slug)
        assert exc.value.status_code == 404


def test_nao_cria_conta_da_plataforma_dentro_de_clinica(ctx):
    db, clinic, *_ = ctx
    svc = UserService(UserRepository(db), supabase_admin=_FakeSupabaseAdmin())

    with pytest.raises(ValueError, match="conta da plataforma"):
        svc.create_user(
            name="Outro Super", email="s@x.com", role="superadmin", clinic_id=clinic.id
        )


def test_nao_cria_segundo_login_para_a_mesma_pessoa(ctx):
    db, clinic, *_ = ctx
    svc = UserService(UserRepository(db), supabase_admin=_FakeSupabaseAdmin())

    with pytest.raises(ValueError, match="mude o papel"):
        svc.create_user(
            name="  fabiana ",
            email="outro@x.com",
            role="professional",
            clinic_id=clinic.id,
        )

    # Nome diferente continua permitido.
    created = svc.create_user(
        name="Juliana", email="juliana@x.com", role="professional", clinic_id=clinic.id
    )
    assert created.clinic_id == clinic.id


def test_virar_conta_da_plataforma_tira_da_clinica(ctx):
    db, clinic, platform, admin, _ = ctx
    svc = UserService(UserRepository(db))

    with pytest.raises(ValueError, match="conta da plataforma"):
        svc.update_user(platform, current_user_id=platform, clinic_id=clinic.id)

    user = svc.update_user(platform, current_user_id=platform, name="Plataforma Lumina")
    db.commit()

    assert user.clinic_id is None
    assert db.get(Professional, platform).clinic_id is None


def test_admin_da_clinica_nao_edita_a_conta_da_plataforma(ctx):
    db, _, platform, admin, _ = ctx
    app.dependency_overrides[get_current_professional_id] = lambda: admin
    app.dependency_overrides[_db] = lambda: db
    app.dependency_overrides[get_user_service] = lambda: UserService(UserRepository(db))
    client = TestClient(app)

    assert (
        client.put(f"/api/v1/users/{platform}", json={"name": "X"}).status_code == 404
    )
    assert client.delete(f"/api/v1/users/{platform}").status_code == 404
    assert [u["id"] for u in client.get("/api/v1/users").json()].count(
        str(platform)
    ) == 0


def test_conta_da_plataforma_nao_cria_link_publico(ctx):
    """A tela de Agenda oferecia um link ("minha-agenda") para a conta da
    plataforma; salvar um slug recriaria o perfil falso na página pública."""
    db, _, platform, admin, _ = ctx
    app.dependency_overrides[get_current_professional_id] = lambda: platform
    app.dependency_overrides[_db] = lambda: db
    client = TestClient(app)

    resp = client.patch("/api/v1/users/me/public-profile", json={"slug": "minha-agenda"})

    assert resp.status_code == 400
    assert "plataforma" in resp.json()["detail"]
    assert db.get(Professional, platform).slug == "plataforma-lumina"

    # Profissional de verdade continua escolhendo o próprio link.
    app.dependency_overrides[get_current_professional_id] = lambda: admin
    resp = client.patch("/api/v1/users/me/public-profile", json={"slug": "fabiana-estetica"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["slug"] == "fabiana-estetica"
