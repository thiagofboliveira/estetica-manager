"""Assistente da página pública, fase 1 (BACKLOG_ASSISTENTE_HIBRIDO.md).

Conteúdo do procedimento, formas de pagamento e WhatsApp no perfil, dúvidas
frequentes (com isolamento real entre profissionais no Postgres), dúvida
escrita no chat (mascarada, com limite) e eventos de lista fixa.
"""

import random
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import tenant_session, unsafe_session_without_tenant
from app.domain.assistant.privacy import mask_personal_data
from app.main import app
from app.models.assistant import AssistantFaq, AssistantQuestion
from app.models.clinic import Clinic
from app.models.event import Event
from app.models.professional import Professional
from app.models.user import User

PROFILE = "/api/v1/users/me/public-profile"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def slug(client: TestClient, headers: dict[str, str]) -> str:
    s = f"dra-assistente-{random.randint(10000, 99999)}"
    r = client.patch(PROFILE, json={"slug": s}, headers=headers)
    assert r.status_code == 200, r.text
    return s


def _public(client: TestClient, slug: str) -> dict:
    r = client.get(f"/api/v1/public/agenda/{slug}")
    assert r.status_code == 200, r.text
    return r.json()


def _procedure(client: TestClient, headers: dict[str, str], **extra) -> dict:
    body = {
        "name": f"Limpeza {uuid.uuid4().hex[:6]}",
        "type": "SERVICE",
        "price": "250.00",
        "estimated_cost": "40.00",
        **extra,
    }
    r = client.post("/api/v1/procedures", json=body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


# --- Máscara de dados pessoais (AST-S2) -------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("meu cpf é 123.456.789-09", "meu cpf é [CPF]"),
        ("me liga no (31) 98765-4321", "me liga no [telefone]"),
        ("+55 31 987654321 por favor", "[telefone] por favor"),
        ("fixo 3333-4444", "fixo [telefone]"),
        ("ana.b+x@gmail.com", "[e-mail]"),
    ],
)
def test_mascara_dado_pessoal(raw: str, expected: str) -> None:
    assert mask_personal_data(raw) == expected


def test_mascara_nao_mexe_em_preco_data_e_quantidade() -> None:
    text = "Quanto custa? Vi R$ 250 no dia 17/12/2026, pacote de 10 sessões por 1500"
    assert mask_personal_data(text) == text


# --- Conteúdo do procedimento (AST-C1) ---------------------------------------


def test_conteudo_do_procedimento_aparece_no_link_publico(client, headers, slug) -> None:
    proc = _procedure(
        client,
        headers,
        description="  Limpeza profunda com extração.  ",
        preparation="Vir sem maquiagem.",
        aftercare="Evitar sol por 48 horas.",
    )
    assert proc["description"] == "Limpeza profunda com extração."

    pub = next(p for p in _public(client, slug)["procedures"] if p["id"] == proc["id"])
    assert pub["preparation"] == "Vir sem maquiagem."
    assert pub["aftercare"] == "Evitar sol por 48 horas."


def test_conteudo_vazio_apaga(client, headers) -> None:
    proc = _procedure(client, headers, aftercare="Evitar sol.")
    r = client.patch(
        f"/api/v1/procedures/{proc['id']}", json={"aftercare": "   "}, headers=headers
    )
    assert r.status_code == 200, r.text
    assert r.json()["aftercare"] is None


# --- Pagamento e WhatsApp no perfil (AST-C3, AST-G5) -------------------------


def test_pagamento_e_whatsapp_no_link_publico(client, headers, slug) -> None:
    r = client.patch(
        PROFILE,
        json={"payment_methods": "Pix e cartão em até 3x", "phone": "(31) 98765-4321"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    assert r.json()["phone"] == "+5531987654321"

    pub = _public(client, slug)
    assert pub["payment_methods"] == "Pix e cartão em até 3x"
    assert pub["whatsapp"] == "5531987654321"


def test_whatsapp_invalido_422_e_vazio_apaga(client, headers) -> None:
    r = client.patch(PROFILE, json={"phone": "123"}, headers=headers)
    assert r.status_code == 422
    assert "WhatsApp inválido" in r.json()["detail"]

    r = client.patch(PROFILE, json={"phone": ""}, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["phone"] is None


# --- Dúvidas frequentes (AST-C2) ---------------------------------------------


def test_crud_de_duvida_frequente_e_link_publico(client, headers, slug) -> None:
    proc = _procedure(client, headers)
    r = client.post(
        "/api/v1/assistant/faqs",
        json={"question": "  Dói?  ", "answer": "Pouco; usamos anestésico.", "procedure_id": proc["id"]},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    faq = r.json()
    assert faq["question"] == "Dói?"

    geral = client.post(
        "/api/v1/assistant/faqs",
        json={"question": "Tem estacionamento?", "answer": "Sim, na rua.", "is_active": False},
        headers=headers,
    ).json()

    ids = {f["id"] for f in _public(client, slug)["faqs"]}
    assert faq["id"] in ids
    assert geral["id"] not in ids  # inativa não aparece

    client.put(f"/api/v1/assistant/faqs/{geral['id']}", json={"is_active": True}, headers=headers)
    assert geral["id"] in {f["id"] for f in _public(client, slug)["faqs"]}

    # Procedimento desativado esconde a dúvida ligada a ele.
    client.delete(f"/api/v1/procedures/{proc['id']}", headers=headers)
    assert faq["id"] not in {f["id"] for f in _public(client, slug)["faqs"]}

    assert client.delete(f"/api/v1/assistant/faqs/{faq['id']}", headers=headers).status_code == 204
    assert client.delete(f"/api/v1/assistant/faqs/{faq['id']}", headers=headers).status_code == 404


def test_duvida_com_procedimento_inexistente_404(client, headers) -> None:
    r = client.post(
        "/api/v1/assistant/faqs",
        json={"question": "Dói?", "answer": "Pouco.", "procedure_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert r.status_code == 404


def _outra_profissional() -> uuid.UUID:
    pid = uuid.uuid4()
    cid = uuid.uuid4()
    with unsafe_session_without_tenant("teste: segunda profissional") as s:
        s.add(Clinic(id=cid, name="Clínica B"))
        s.flush()
        s.add(
            User(
                id=pid,
                clinic_id=cid,
                name="Profissional B",
                email=f"b-{pid.hex[:8]}@example.com",
                role="admin",
                is_superuser=False,
                is_active=True,
            )
        )
        s.flush()
        s.add(
            Professional(
                id=pid,
                user_id=pid,
                clinic_id=cid,
                name="Profissional B",
                timezone="America/Sao_Paulo",
                is_active=True,
            )
        )
        s.commit()
    return pid


def test_duvida_de_outra_profissional_nao_aparece_nem_edita(client, headers) -> None:
    """Isolamento real no Postgres (RLS + repositório): A não vê nem altera a dúvida de B."""
    other = _outra_profissional()
    with tenant_session(other) as s:
        faq = AssistantFaq(professional_id=other, question="Segredo de B?", answer="Só de B.")
        s.add(faq)
        s.flush()
        faq_id = faq.id

    ids = {f["id"] for f in client.get("/api/v1/assistant/faqs", headers=headers).json()}
    assert str(faq_id) not in ids
    r = client.put(f"/api/v1/assistant/faqs/{faq_id}", json={"answer": "invadido"}, headers=headers)
    assert r.status_code == 404
    assert client.delete(f"/api/v1/assistant/faqs/{faq_id}", headers=headers).status_code == 404

    with tenant_session(other) as s:
        assert s.get(AssistantFaq, faq_id).answer == "Só de B."


# --- Dúvida escrita no chat (AST-G3, AST-S1, AST-S2) -------------------------


def test_duvida_escrita_e_mascarada_e_aparece_para_a_profissional(client, headers, slug) -> None:
    marker = uuid.uuid4().hex[:6]
    r = client.post(
        f"/api/v1/public/agenda/{slug}/assistant/questions",
        json={"text": f"Faz em gestante {marker}? Meu zap é (31) 98765-4321", "origin": "whatsapp"},
    )
    assert r.status_code == 201, r.text

    recent = client.get("/api/v1/assistant/questions", headers=headers).json()
    mine = next(q for q in recent if marker in q["text"])
    assert mine["text"] == f"Faz em gestante {marker}? Meu zap é [telefone]"
    assert mine["origin"] == "whatsapp"
    assert all("98765" not in q["text"] for q in recent)

    with unsafe_session_without_tenant("teste: nada sem máscara no banco") as s:
        texts = s.scalars(select(AssistantQuestion.text)).all()
    assert all("98765-4321" not in t for t in texts)


def test_duvida_escrita_tem_limite_por_ip(client, slug) -> None:
    url = f"/api/v1/public/agenda/{slug}/assistant/questions"
    codes = [client.post(url, json={"text": f"Dúvida {i}"}).status_code for i in range(11)]
    assert codes[:10] == [201] * 10
    assert codes[10] == 429


def test_duvida_tem_teto_por_profissional_mesmo_trocando_de_ip(
    client, slug, monkeypatch
) -> None:
    """X-Forwarded-For pode ser forjado: trocar de "IP" não enche a caixa dela."""
    from app.api.v1 import public_agenda

    # Simula um IP novo a cada chamada: o limite por IP nunca dispara.
    monkeypatch.setattr(public_agenda._question_rate_limiter, "_max_calls", 10_000)
    url = f"/api/v1/public/agenda/{slug}/assistant/questions"
    codes = [client.post(url, json={"text": f"Dúvida {i}"}).status_code for i in range(31)]
    assert codes[:30] == [201] * 30
    assert codes[30] == 429


def test_duvida_em_link_inexistente_404(client) -> None:
    r = client.post(
        "/api/v1/public/agenda/nao-existe-xyz/assistant/questions", json={"text": "Oi, tudo bem?"}
    )
    assert r.status_code == 404


def test_origem_fora_da_lista_422(client, slug) -> None:
    r = client.post(
        f"/api/v1/public/agenda/{slug}/assistant/questions",
        json={"text": "Quanto custa?", "origin": "<script>"},
    )
    assert r.status_code == 422


# --- Eventos do chat (AST-M1) ------------------------------------------------


def test_evento_da_lista_fixa_e_gravado(client, headers, slug) -> None:
    r = client.post(
        f"/api/v1/public/agenda/{slug}/assistant/events",
        json={"name": "assistant_button_used", "detail": "precos", "origin": "instagram"},
    )
    assert r.status_code == 204, r.text

    prof_id = uuid.UUID(client.get("/api/v1/users/me", headers=headers).json()["id"])
    with tenant_session(prof_id) as s:
        ev = s.scalars(
            select(Event)
            .where(Event.name == "assistant_button_used")
            .order_by(Event.created_at.desc())
        ).first()
    assert ev is not None
    assert ev.payload == {"origin": "instagram", "detail": "precos"}


@pytest.mark.parametrize(
    "body",
    [
        {"name": "public_booking_created"},  # evento interno não pode vir de fora
        {"name": "assistant_opened", "detail": "Texto Livre!"},
    ],
)
def test_evento_fora_da_lista_422(client, slug, body) -> None:
    r = client.post(f"/api/v1/public/agenda/{slug}/assistant/events", json=body)
    assert r.status_code == 422


def test_aceite_de_termos_devolve_o_perfil_publico(client, headers, slug) -> None:
    """O app troca o usuário pela resposta do aceite. Sem o slug nela, a
    profissional nova "perdia" o link (e o chat) até recarregar a página."""
    client.patch(PROFILE, json={"payment_methods": "Pix"}, headers=headers)
    r = client.post(
        "/api/v1/users/me/accept-terms", json={"terms_version": "2026-09-v1"}, headers=headers
    )
    assert r.status_code == 200, r.text
    assert r.json()["slug"] == slug
    assert r.json()["payment_methods"] == "Pix"


def test_usuario_logado_traz_o_nome_da_clinica(client, headers) -> None:
    """O rodapé do menu e as mensagens do WhatsApp usam o nome da clínica;
    antes /users/me nunca o preenchia e tudo virava "Clínica Principal"."""
    me = client.get("/api/v1/users/me", headers=headers).json()
    assert me["clinic_id"] is not None
    assert me["clinic_name"] == "Clínica Zero (teste)"
