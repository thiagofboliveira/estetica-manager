"""RC-01: GET /patients/{id}/timeline contra o Postgres real."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import tenant_session, unsafe_session_without_tenant
from app.main import app
from app.models.anamnesis import AnamnesisSubmission
from app.models.clinic import Clinic
from app.models.loyalty import LoyaltyTransaction
from app.models.professional import Professional
from app.models.user import User

pytestmark = pytest.mark.skipif(
    not settings.DEV_AUTH_SECRET, reason="requer DEV_AUTH_SECRET + Postgres real"
)


def _login(client: TestClient, email: str | None = None) -> dict[str, str]:
    r = client.post("/dev/login", json={"email": email} if email else None)
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _prof_id(h: dict[str, str]) -> uuid.UUID:
    token = h["Authorization"].split()[1]
    return uuid.UUID(jwt.decode(token, options={"verify_signature": False})["sub"])


def _setup(client: TestClient, h: dict[str, str], price: str = "200.00"):
    m = uuid.uuid4().hex[:8]
    pat = client.post(
        "/api/v1/patients", json={"name": f"Timeline {m}", "phone": "11987654321"}, headers=h
    ).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Peeling {m}", "price": price, "estimated_cost": "20.00"},
        headers=h,
    ).json()
    return m, pat, proc


def _sell(client, h, m, pat, proc, qty=1, sale_type="SINGLE"):
    r = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": sale_type,
            "items": [{"procedure_id": proc["id"], "quantity": qty}],
            "payment_method": "PIX",
            "installments": 1,
        },
        headers={**h, "Idempotency-Key": f"tl-{m}-{uuid.uuid4().hex[:6]}"},
    )
    assert r.status_code in (200, 201), r.text
    return r.json()


def test_linha_do_tempo_completa_ordem_e_conteudo() -> None:
    client = TestClient(app)
    h = _login(client)
    m, pat, proc = _setup(client, h)
    now = datetime.now(UTC)

    # Pacote de 3 sessões: uma concluída, uma agendada, uma pendente (fora).
    sale = _sell(client, h, m, pat, proc, qty=3, sale_type="PACKAGE")
    s1, s2 = sale["sessions"][0]["id"], sale["sessions"][1]["id"]
    assert client.patch(
        f"/api/v1/sessions/{s1}",
        json={"scheduled_at": (now - timedelta(days=2)).isoformat()},
        headers=h,
    ).status_code == 200
    assert client.patch(f"/api/v1/sessions/{s1}", json={"status": "COMPLETED"}, headers=h).status_code == 200
    assert client.patch(
        f"/api/v1/sessions/{s2}",
        json={"scheduled_at": (now + timedelta(days=5)).isoformat()},
        headers=h,
    ).status_code == 200

    # Reserva ainda não convertida.
    bk = client.post(
        "/api/v1/bookings",
        json={
            "patient_id": pat,
            "procedure_id": proc["id"],
            "scheduled_at": (now + timedelta(days=9)).isoformat(),
        },
        headers=h,
    )
    assert bk.status_code == 201, bk.text

    # Foto, ficha com risco e pontos.
    ph = client.post(
        f"/api/v1/patients/{pat}/photos",
        json={
            "photo_type": "BEFORE",
            "image_url": "data:image/png;base64,AAAA",
            "procedure_id": proc["id"],
            "captured_at": (now - timedelta(days=1)).isoformat(),
        },
        headers=h,
    )
    assert ph.status_code == 201, ph.text
    template_id = client.get("/api/v1/anamnesis/template", headers=h).json()["id"]
    with tenant_session(_prof_id(h)) as sess:
        sess.add(
            AnamnesisSubmission(
                professional_id=_prof_id(h),
                template_id=uuid.UUID(template_id),
                patient_id=uuid.UUID(pat),
                patient_name="Timeline",
                answers={"segredo": "dado de saude"},
                has_risk_alerts=True,
                submitted_at=now - timedelta(hours=3),
            )
        )
        sess.add(
            LoyaltyTransaction(
                professional_id=_prof_id(h),
                patient_id=uuid.UUID(pat),
                transaction_type="BONUS",
                points=30,
                balance_after=30,
                description="Cortesia teste",
            )
        )

    r = client.get(f"/api/v1/patients/{pat}/timeline", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    items = body["items"]
    assert body["has_more"] is False and body["limit"] == 50

    # Ordem decrescente, sem repetir.
    times = [i["occurred_at"] for i in items]
    assert times == sorted(times, reverse=True)
    assert len({i["ref_id"] for i in items}) == len(items)

    by_type: dict[str, list[dict]] = {}
    for i in items:
        by_type.setdefault(i["type"], []).append(i)
    assert set(by_type) == {"SESSION", "SALE", "BOOKING", "ANAMNESIS", "PHOTO", "LOYALTY"}
    assert len(by_type["SESSION"]) == 2  # a PENDING não aparece

    sale_ev = by_type["SALE"][0]
    assert sale_ev["amount"] == "600.00"  # string (I1)
    assert sale_ev["status"] == "ACTIVE"
    assert "Pix" in sale_ev["detail"] and proc["name"] in sale_ev["title"]

    done = next(e for e in by_type["SESSION"] if e["status"] == "COMPLETED")
    assert done["detail"] == "Sessão 1 de 3" and done["amount"] is None
    sched = next(e for e in by_type["SESSION"] if e["status"] == "SCHEDULED")
    assert sched["detail"] == "Sessão 2 de 3"

    assert by_type["BOOKING"][0]["amount"] is None
    assert by_type["ANAMNESIS"][0]["status"] == "RISK_ALERT"
    assert "dado de saude" not in r.text and "AAAA" not in r.text
    assert by_type["PHOTO"][0]["status"] == "BEFORE"
    assert by_type["LOYALTY"][0]["title"] == "+30 pontos de fidelidade"
    # Reserva (+9d) é o primeiro; sessão agendada (+5d) vem antes da venda.
    assert items[0]["type"] == "BOOKING"
    assert items.index(by_type["SESSION"][0]) < items.index(sale_ev)


def test_venda_cancelada_aparece_como_cancelada_e_paginacao() -> None:
    client = TestClient(app)
    h = _login(client)
    m, pat, proc = _setup(client, h)
    ids = []
    for _ in range(3):
        sale = _sell(client, h, m, pat, proc)
        ids.append(sale["id"])
    assert client.post(f"/api/v1/sales/{ids[0]}/cancel", headers=h).status_code in (200, 204)

    full = client.get(f"/api/v1/patients/{pat}/timeline", headers=h).json()
    sales = [i for i in full["items"] if i["type"] == "SALE"]
    assert len(sales) == 3
    assert {s["status"] for s in sales} >= {"ACTIVE", "CANCELLED"}

    n = len(full["items"])
    got: list[str] = []
    offset = 0
    while True:
        p = client.get(
            f"/api/v1/patients/{pat}/timeline", params={"limit": 2, "offset": offset}, headers=h
        ).json()
        got += [i["ref_id"] for i in p["items"]]
        if not p["has_more"]:
            break
        offset += 2
    assert got == [i["ref_id"] for i in full["items"]] and len(got) == n


def test_paciente_sem_historico_devolve_lista_vazia() -> None:
    client = TestClient(app)
    h = _login(client)
    pat = client.post("/api/v1/patients", json={"name": "Vazia"}, headers=h).json()["id"]
    body = client.get(f"/api/v1/patients/{pat}/timeline", headers=h).json()
    assert body["items"] == [] and body["has_more"] is False


def test_paciente_de_outro_tenant_da_404_nunca_403() -> None:
    client = TestClient(app)
    h = _login(client)
    _, pat, _ = _setup(client, h)

    cid, uid = uuid.uuid4(), uuid.uuid4()
    email = f"outra_{uid.hex[:8]}@example.com"
    with unsafe_session_without_tenant("provision tenant B for timeline test") as s:
        s.add(Clinic(id=cid, name=f"Clínica B {cid.hex[:4]}"))
        s.flush()
        s.add(User(id=uid, clinic_id=cid, name="Outra", email=email, role="admin", is_active=True))
        s.flush()
        s.add(Professional(id=uid, user_id=uid, clinic_id=cid, name="Outra",
                           timezone="America/Sao_Paulo", is_active=True))
        s.commit()

    hb = _login(client, email)
    assert _prof_id(hb) == uid
    r = client.get(f"/api/v1/patients/{pat}/timeline", headers=hb)
    assert r.status_code == 404, r.text
    assert client.get(f"/api/v1/patients/{uuid.uuid4()}/timeline", headers=hb).status_code == 404
