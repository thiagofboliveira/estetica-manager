"""Trava contra a divergência código x banco em enums.

Aconteceu: o modelo cancelava venda com SaleStatus.CANCELLED, mas o tipo nativo
sale_status do Postgres só tinha ACTIVE e REFUNDED. Cancelar de verdade dava erro 500 e
nenhum teste via, porque os de cancelamento usavam mocks. Aqui cada Enum do SQLAlchemy
é comparado, no banco real, com os valores do tipo nativo.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import Enum, text

import app.models  # noqa: F401  (registra todos os modelos no metadata)
from app.db.session import unsafe_session_without_tenant
from app.main import app
from app.models.base import Base


def test_todo_enum_do_codigo_existe_no_tipo_nativo_do_banco() -> None:
    with unsafe_session_without_tenant("teste: comparar enums do código com o banco") as s:
        rows = s.execute(
            text(
                "select t.typname, e.enumlabel from pg_type t "
                "join pg_enum e on e.enumtypid = t.oid"
            )
        ).all()
    db: dict[str, set[str]] = {}
    for typname, label in rows:
        db.setdefault(typname, set()).add(label)

    divergencias = []
    for table in Base.metadata.tables.values():
        for col in table.columns:
            t = col.type
            if isinstance(t, Enum) and t.name in db:
                faltam = set(t.enums) - db[t.name]
                if faltam:
                    divergencias.append(f"{table.name}.{col.name} ({t.name}): faltam {sorted(faltam)}")
    assert not divergencias, "enum do código sem valor no banco: " + "; ".join(divergencias)


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _sell(client: TestClient, h: dict) -> str:
    m = uuid.uuid4().hex[:8]
    pat = client.post("/api/v1/patients", json={"name": f"Enum {m}", "phone": "11987654321"}, headers=h).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Proc Enum {m}", "price": "100.00", "estimated_cost": "10.00"},
        headers=h,
    ).json()["id"]
    r = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers={**h, "Idempotency-Key": f"en-{m}"},
    )
    assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def test_cancelar_e_estornar_venda_funcionam_no_postgres_de_verdade() -> None:
    client = TestClient(app)
    h = _headers(client)

    cancelled = client.post(f"/api/v1/sales/{_sell(client, h)}/cancel", headers=h)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "CANCELLED"

    refunded = client.post(f"/api/v1/sales/{_sell(client, h)}/refund", headers=h)
    assert refunded.status_code == 200, refunded.text
    assert refunded.json()["status"] == "REFUNDED"
