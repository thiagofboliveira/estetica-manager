"""Fichas soltas: ligação automática ao enviar, vínculo manual e lista sem fichas vazias."""

import random
import uuid

from fastapi.testclient import TestClient

from app.db.session import unsafe_session_without_tenant
from app.main import app
from app.models.clinic import Clinic
from app.models.professional import Professional
from app.models.user import User

TOKEN_URL = "/api/v1/anamnesis/submissions/token"


def _login(client: TestClient, email: str | None = None) -> dict[str, str]:
    r = client.post("/dev/login", json={"email": email} if email else None)
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _phone() -> str:
    return f"119{random.randint(10_000_000, 99_999_999)}"


def _generic_link(client, h) -> str:
    """O link geral da página Anamnese: nasce sem cliente e sem reserva."""
    return client.post(TOKEN_URL, headers=h).json()["public_token"]


def _submit(client, token: str, name: str, phone: str | None):
    questions = client.get(f"/api/v1/public/anamnesis/{token}").json()["questions"]
    answers = {}
    for q in questions:
        answers[q["id"]] = "Nada" if q["field_type"] in ("text", "long_text") else "no"
    r = client.post(
        f"/api/v1/public/anamnesis/{token}",
        json={
            "patient_name": name,
            "patient_phone": phone,
            "answers": answers,
            "signature_name": name,
            "signature_image": "data:image/png;base64,x",
            "tcle_accepted": True,
        },
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_ficha_solta_liga_sozinha_pelo_telefone_e_nome() -> None:
    client = TestClient(app)
    h = _login(client)
    phone = _phone()
    m = uuid.uuid4().hex[:6]
    patient = client.post(
        "/api/v1/patients", json={"name": f"Joana {m}", "phone": phone}, headers=h
    ).json()

    sub = _submit(client, _generic_link(client, h), f"joana {m}", f"({phone[:2]}) {phone[2:]}")
    assert sub["patient_id"] == patient["id"]
    assert sub["patient_linked_via"] == "AUTO_PHONE"
    assert sub["patient_linked_at"] is not None
    # Aparece na ficha dela (antes ficava só na lista geral).
    mine = client.get(f"/api/v1/anamnesis/patient/{patient['id']}", headers=h).json()
    assert any(s["id"] == sub["id"] for s in mine)


def test_sem_certeza_fica_solta() -> None:
    client = TestClient(app)
    h = _login(client)
    phone = _phone()
    m = uuid.uuid4().hex[:6]
    for name in (f"Ana {m}", f"Ana Clara {m}"):  # mesmo celular, mesmo primeiro nome
        client.post("/api/v1/patients", json={"name": name, "phone": phone}, headers=h)

    assert _submit(client, _generic_link(client, h), "Ana", phone)["patient_id"] is None
    # Nome que não é de ninguém naquele número também não liga.
    assert _submit(client, _generic_link(client, h), "Carla", phone)["patient_id"] is None
    # Sem telefone, não há como saber.
    assert _submit(client, _generic_link(client, h), f"Ana {m}", None)["patient_id"] is None


def test_vincular_e_desvincular_a_mao_e_filtro_de_soltas() -> None:
    client = TestClient(app)
    h = _login(client)
    m = uuid.uuid4().hex[:6]
    sub = _submit(client, _generic_link(client, h), f"Sem Telefone {m}", None)
    patient = client.post("/api/v1/patients", json={"name": f"Dona {m}"}, headers=h).json()

    soltas = client.get(
        "/api/v1/anamnesis/submissions",
        params={"only_unlinked": True, "page_size": 100},
        headers=h,
    ).json()
    assert any(s["id"] == sub["id"] for s in soltas["items"])

    url = f"/api/v1/anamnesis/submissions/{sub['id']}/patient"
    linked = client.put(url, json={"patient_id": patient["id"]}, headers=h)
    assert linked.status_code == 200, linked.text
    assert linked.json()["patient_linked_via"] == "MANUAL"
    soltas = client.get(
        "/api/v1/anamnesis/submissions", params={"only_unlinked": True, "page_size": 100}, headers=h
    ).json()
    assert all(s["id"] != sub["id"] for s in soltas["items"])

    unlinked = client.put(url, json={"patient_id": None}, headers=h).json()
    assert unlinked["patient_id"] is None and unlinked["patient_linked_via"] is None

    assert client.put(url, json={"patient_id": str(uuid.uuid4())}, headers=h).status_code == 404


def test_lista_esconde_ficha_vazia_mas_o_link_segue_valendo() -> None:
    client = TestClient(app)
    h = _login(client)
    token = _generic_link(client, h)
    listed = client.get("/api/v1/anamnesis/submissions", params={"page_size": 100}, headers=h).json()
    assert all(s["public_token"] != token for s in listed["items"])
    with_pending = client.get(
        "/api/v1/anamnesis/submissions",
        params={"page_size": 100, "include_pending": True},
        headers=h,
    ).json()
    assert any(s["public_token"] == token for s in with_pending["items"])
    assert client.get(f"/api/v1/public/anamnesis/{token}").status_code == 200


def test_outra_profissional_nao_vincula_nem_ve_a_ficha() -> None:
    client = TestClient(app)
    h = _login(client)
    m = uuid.uuid4().hex[:6]
    sub = _submit(client, _generic_link(client, h), f"Isolada {m}", None)
    mine = client.post("/api/v1/patients", json={"name": f"Minha {m}"}, headers=h).json()

    cid, uid = uuid.uuid4(), uuid.uuid4()
    email = f"outra_{uid.hex[:8]}@example.com"
    with unsafe_session_without_tenant("provision tenant B for anamnesis link test") as s:
        s.add(Clinic(id=cid, name=f"Clínica B {cid.hex[:4]}"))
        s.flush()
        s.add(User(id=uid, clinic_id=cid, name="Outra", email=email, role="admin", is_active=True))
        s.flush()
        s.add(Professional(id=uid, user_id=uid, clinic_id=cid, name="Outra",
                           timezone="America/Sao_Paulo", is_active=True))
        s.commit()
    hb = _login(client, email)

    url = f"/api/v1/anamnesis/submissions/{sub['id']}/patient"
    # Ficha de A, vista por B: 404 (nunca 403).
    assert client.put(url, json={"patient_id": None}, headers=hb).status_code == 404
    # B tenta ligar a ficha dele a uma cliente de A: cliente não existe para B.
    sub_b = _submit(client, _generic_link(client, hb), f"Da B {m}", None)
    r = client.put(
        f"/api/v1/anamnesis/submissions/{sub_b['id']}/patient",
        json={"patient_id": mine["id"]},
        headers=hb,
    )
    assert r.status_code == 404
