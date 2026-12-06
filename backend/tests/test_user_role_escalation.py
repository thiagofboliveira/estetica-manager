"""Regressão: admin de clínica não pode se promover (nem promover outro) a superadmin."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import _db, get_current_professional_id, get_user_service
from app.main import app
from app.models.clinic import Clinic
from app.models.professional import Professional
from app.models.user import User
from app.repositories.user import UserRepository
from app.services.user_service import UserService

ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Local = sessionmaker(bind=ENGINE, autoflush=False, expire_on_commit=False)


@pytest.fixture
def ctx():
    for t in (Clinic, User, Professional):
        t.__table__.create(bind=ENGINE, checkfirst=True)
    db = Local()
    clinic = Clinic(id=uuid4(), name="C")
    admin = User(id=uuid4(), name="A", email="a@x.com", role="admin", clinic_id=clinic.id)
    other = User(id=uuid4(), name="B", email="b@x.com", role="user", clinic_id=clinic.id)
    db.add_all([clinic, admin, other])
    db.commit()
    app.dependency_overrides[get_current_professional_id] = lambda: admin.id
    app.dependency_overrides[_db] = lambda: db
    app.dependency_overrides[get_user_service] = lambda: UserService(UserRepository(db))
    yield TestClient(app), admin, other
    app.dependency_overrides.clear()
    db.close()
    for t in (Professional, User, Clinic):
        t.__table__.drop(bind=ENGINE, checkfirst=True)


def test_admin_nao_se_promove_a_superadmin(ctx):
    client, admin, _ = ctx
    r = client.put(f"/api/v1/users/{admin.id}", json={"role": "superadmin"})
    assert r.status_code == 403


def test_admin_nao_promove_outro_a_superadmin(ctx):
    client, _, other = ctx
    r = client.put(f"/api/v1/users/{other.id}", json={"role": "superadmin"})
    assert r.status_code == 403


def test_admin_nao_altera_o_proprio_papel(ctx):
    client, admin, _ = ctx
    r = client.put(f"/api/v1/users/{admin.id}", json={"role": "user"})
    assert r.status_code == 403


def test_admin_nao_cria_superadmin(ctx):
    client, _, _ = ctx
    r = client.post(
        "/api/v1/users",
        json={"name": "Novo", "email": "n@x.com", "role": "superadmin"},
    )
    assert r.status_code == 403


def test_admin_pode_rebaixar_outro_usuario(ctx):
    client, _, other = ctx
    r = client.put(f"/api/v1/users/{other.id}", json={"role": "receptionist"})
    assert r.status_code == 200
    assert UUID(r.json()["id"]) == other.id
