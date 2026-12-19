"""LGPD: exportar leva o histórico todo e anonimizar não deixa dado de
saúde nem foto para trás. Contra o Postgres real."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import tenant_session
from app.main import app
from app.models.anamnesis import AnamnesisSubmission

pytestmark = pytest.mark.skipif(
    not settings.DEV_AUTH_SECRET, reason="requer DEV_AUTH_SECRET + Postgres real"
)


def _login(client: TestClient) -> dict[str, str]:
    r = client.post("/dev/login")
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _prof_id(h: dict[str, str]) -> uuid.UUID:
    token = h["Authorization"].split()[1]
    return uuid.UUID(jwt.decode(token, options={"verify_signature": False})["sub"])


def _paciente_com_historico(client: TestClient, h: dict[str, str]) -> tuple[str, str]:
    m = uuid.uuid4().hex[:8]
    now = datetime.now(UTC)
    pat = client.post(
        "/api/v1/patients",
        json={
            "name": f"Titular {m}",
            "phone": "11987650000",
            "notes": "Alergia a iodo",
        },
        headers=h,
    ).json()["id"]
    proc = client.post(
        "/api/v1/procedures",
        json={"name": f"Peeling {m}", "price": "150.00", "estimated_cost": "20.00"},
        headers=h,
    ).json()
    sale = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc["id"], "quantity": 1}],
            "payment_method": "PIX",
            "installments": 1,
            "notes": f"Paga pela Titular {m}",
        },
        headers={**h, "Idempotency-Key": f"lgpd-{m}"},
    )
    assert sale.status_code in (200, 201), sale.text
    bk = client.post(
        "/api/v1/bookings",
        json={
            "patient_id": pat,
            "procedure_id": proc["id"],
            "scheduled_at": (now + timedelta(days=7)).isoformat(),
            "note": "Prefere manhã",
        },
        headers=h,
    )
    assert bk.status_code == 201, bk.text
    ph = client.post(
        f"/api/v1/patients/{pat}/photos",
        json={"photo_type": "BEFORE", "image_url": "data:image/png;base64,AAAA"},
        headers=h,
    )
    assert ph.status_code == 201, ph.text

    template = client.get("/api/v1/anamnesis/template", headers=h).json()
    question = template["questions"][0]
    with tenant_session(_prof_id(h)) as sess:
        sess.add(
            AnamnesisSubmission(
                professional_id=_prof_id(h),
                template_id=uuid.UUID(template["id"]),
                patient_id=uuid.UUID(pat),
                patient_name=f"Titular {m}",
                patient_phone="11987650000",
                answers={question["id"]: "Sim, uso isotretinoína"},
                has_risk_alerts=True,
                risk_alerts_summary=["Usa medicamento"],
                signature_name=f"Titular {m}",
                signature_image="data:image/png;base64,assinatura",
                tcle_accepted=True,
                tcle_accepted_at=now,
                client_ip="200.1.2.3",
                submitted_at=now - timedelta(hours=1),
            )
        )
    return pat, question["title"]


def test_exportar_leva_anamnese_fotos_reservas_sessoes_e_vendas() -> None:
    client = TestClient(app)
    h = _login(client)
    pat, question_title = _paciente_com_historico(client, h)

    r = client.get(f"/api/v1/patients/{pat}/export", headers=h)
    assert r.status_code == 200, r.text
    data = r.json()

    assert data["notes"] == "Alergia a iodo"
    [ficha] = data["anamneses"]
    assert ficha["answers"] == [
        {"question": question_title, "answer": "Sim, uso isotretinoína"}
    ]
    assert ficha["terms_accepted"] is True
    assert len(data["photos"]) == 1
    assert data["photos"][0]["image_url"].startswith("data:image/png")
    assert [b["note"] for b in data["bookings"]] == ["Prefere manhã"]
    assert len(data["sessions"]) == 1
    [venda] = data["sales"]
    assert venda["gross_amount"] == "150.00"  # I1: string, não float
    assert len(venda["procedures"]) == 1


def test_anonimizar_apaga_anamnese_foto_e_textos_livres() -> None:
    client = TestClient(app)
    h = _login(client)
    pat, _ = _paciente_com_historico(client, h)

    r = client.post(f"/api/v1/patients/{pat}/anonymize", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["name"].startswith("Anonimizado_")

    # O que sobra para a guarda fiscal: a venda e a sessão, sem texto livre.
    data = client.get(f"/api/v1/patients/{pat}/export", headers=h).json()
    assert data["phone"] is None and data["notes"] is None
    assert data["photos"] == []
    assert data["anamneses"][0]["answers"] == []
    assert data["anamneses"][0]["risk_alerts"] == []
    assert data["anamneses"][0]["signature_name"] is None
    assert all(b["note"] is None for b in data["bookings"])
    assert len(data["sales"]) == 1 and data["sales"][0]["gross_amount"] == "150.00"

    # Direto no banco: nada de saúde, assinatura ou IP na ficha.
    with tenant_session(_prof_id(h)) as sess:
        sub = sess.query(AnamnesisSubmission).filter_by(patient_id=uuid.UUID(pat)).one()
        assert sub.answers == {}
        assert sub.has_risk_alerts is False
        assert sub.signature_image is None
        assert sub.client_ip is None
        assert sub.patient_phone is None
        assert sub.patient_name.startswith("Anonimizado_")
