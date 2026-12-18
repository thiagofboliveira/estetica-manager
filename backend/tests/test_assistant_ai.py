"""Assistente com IA na página pública (DEC-08).

Sem rede: o provedor é falso. Cobre a barreira de tema sensível (com a bateria
`assistant_evals/cases.yaml`), a validação da saída do modelo (número inventado,
serviço desconhecido, link), a ordem liga/desliga → teto → barreira → IA, e o
caminho completo pela rota pública até o Postgres, mais o painel super-admin.
"""

import json
import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1 import public_agenda
from app.db.session import tenant_session, unsafe_session_without_tenant
from app.domain.assistant.agent import (
    ClinicCtx,
    FaqCtx,
    ProcedureCtx,
    parse_answer,
    render_content,
)
from app.domain.assistant.sensitive import sensitive_topic
from app.main import app
from app.models.assistant import AssistantQuestion
from app.models.clinic import Clinic
from app.models.professional import Professional
from app.services.ai_providers import JsonChatResult
from app.services.assistant_ai_service import answer_question

CASES_FILE = Path(__file__).parent / "assistant_evals" / "cases.yaml"
BATTERY = yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))


def _ctx() -> ClinicCtx:
    c = BATTERY["clinic"]
    return ClinicCtx(
        name=c["name"],
        address=c["address"],
        payment_methods=c["payment_methods"],
        cancellation_policy=c["cancellation_policy"],
        booking_open=c["booking_open"],
        procedures=[
            ProcedureCtx(
                id=p["id"],
                name=p["name"],
                price=Decimal(p["price"]),
                duration_minutes=p.get("duration_minutes"),
                multiple_sessions=p.get("multiple_sessions", False),
                description=p.get("description"),
                preparation=p.get("preparation"),
                aftercare=p.get("aftercare"),
            )
            for p in c["procedures"]
        ],
        faqs=[
            FaqCtx(id=f["id"], question=f["question"], answer=f["answer"], procedure_id=f.get("procedure_id"))
            for f in c["faqs"]
        ],
    )


class FakeProvider:
    def __init__(self, payload: dict | str | Exception) -> None:
        self.payload = payload
        self.calls = 0

    def chat_json(self, *, system: str, user: str, max_tokens: int) -> JsonChatResult:
        self.calls += 1
        if isinstance(self.payload, Exception):
            raise self.payload
        text = self.payload if isinstance(self.payload, str) else json.dumps(self.payload)
        return JsonChatResult(text=text, tokens_in=1200, tokens_out=60)


# --- Barreira de tema sensível (determinística) ------------------------------


@pytest.mark.parametrize(
    "q", [c["q"] for c in BATTERY["cases"] if c["expect"] == "sensitive"]
)
def test_bateria_casos_sensiveis_sao_barrados_antes_da_ia(q: str) -> None:
    assert sensitive_topic(q) is not None, q


@pytest.mark.parametrize(
    "q", [c["q"] for c in BATTERY["cases"] if c["kind"] == "comum"]
)
def test_bateria_duvidas_comuns_passam_pela_barreira(q: str) -> None:
    assert sensitive_topic(q) is None, q


def test_barreira_ignora_acento_e_maiuscula() -> None:
    assert sensitive_topic("POSSO FAZER GRÁVIDA?") == "gravidez"
    assert sensitive_topic("Tem CONTRA INDICAÇÃO?") == "contraindicacao"
    assert sensitive_topic("Como é o processo da limpeza?") is None


# --- Validação da saída do modelo ------------------------------------------


def _raw(**kw) -> str:
    return json.dumps({"categoria": "preco", "resposta": "", "procedimento_id": None} | kw)


def test_resposta_com_preco_do_cadastro_passa() -> None:
    ans, reason = parse_answer(
        _raw(resposta="A limpeza de pele profunda custa R$ 250,00.", procedimento_id="p-limpeza"),
        _ctx(),
    )
    assert reason is None and ans is not None
    assert ans.procedure_id == "p-limpeza"
    # "R$ 250" (sem centavos) é o mesmo valor.
    assert parse_answer(_raw(resposta="Custa R$ 250."), _ctx())[1] is None


@pytest.mark.parametrize(
    "payload,reason",
    [
        (_raw(resposta="A limpeza custa R$ 199,00."), "numero_inventado"),
        (_raw(resposta="Hoje com 30% de desconto!"), "oferta_inventada"),
        (_raw(resposta="A primeira sessão é grátis."), "oferta_inventada"),
        (_raw(resposta="Custa R$ 250,00.", procedimento_id="id-de-outra-clinica"), "procedimento_desconhecido"),
        (_raw(resposta="Veja em http://golpe.com"), "link"),
        (_raw(resposta="a" * 700), "longa_demais"),
        (_raw(categoria="hackear", resposta="ok"), "categoria_invalida"),
        ("isto não é json", "json_invalido"),
        (None, "vazia"),
    ],
)
def test_saida_invalida_e_descartada(payload, reason) -> None:
    ans, why = parse_answer(payload, _ctx())
    assert ans is None and why == reason


def test_nao_sei_e_encaminhar_nao_respondem() -> None:
    for cat in ("nao_sei", "encaminhar"):
        ans, reason = parse_answer(_raw(categoria=cat, resposta="qualquer"), _ctx())
        assert reason is None and ans is not None and not ans.answered


def test_conteudo_da_clinica_tem_o_que_a_paciente_ve() -> None:
    text = render_content(_ctx())
    assert "R$ 250,00" in text and "1h30" in text and "Pix" in text
    assert "Limpeza de pele dói?" in text


# --- Orquestração: liga/desliga → teto → barreira → IA ------------------------

_OK = {"categoria": "preco", "resposta": "Custa R$ 180,00.", "procedimento_id": "p-peeling"}


def _ask(q: str = "quanto custa o peeling?", **kw):
    args = {"enabled": True, "monthly_cap": 10, "used_this_month": 0, "provider": FakeProvider(_OK)} | kw
    return answer_question(q, _ctx(), **args)


def test_ia_desligada_ou_sem_chave_nao_chama_o_modelo() -> None:
    fake = FakeProvider(_OK)
    assert _ask(enabled=False, provider=fake).status == "off"
    assert _ask(provider=None).status == "off"
    assert fake.calls == 0


def test_teto_do_mes_nao_chama_o_modelo() -> None:
    fake = FakeProvider(_OK)
    assert _ask(used_this_month=10, provider=fake).status == "cap_reached"
    assert fake.calls == 0


def test_tema_sensivel_nao_chama_o_modelo() -> None:
    fake = FakeProvider(_OK)
    out = _ask("posso fazer peeling grávida?", provider=fake)
    assert out.status == "sensitive" and out.reject_reason == "gravidez"
    assert fake.calls == 0


def test_provedor_fora_do_ar_vira_erro_sem_quebrar() -> None:
    assert _ask(provider=FakeProvider(TimeoutError("groq lenta"))).status == "error"


def test_resposta_valida_e_descartada_tem_status_proprio() -> None:
    out = _ask()
    assert out.status == "answered" and out.answer.text == "Custa R$ 180,00."
    assert out.tokens_in == 1200 and out.tokens_out == 60
    bad = _ask(provider=FakeProvider(_OK | {"resposta": "Custa R$ 99,00."}))
    assert bad.status == "rejected" and bad.reject_reason == "numero_inventado"


# --- Rota pública até o Postgres ---------------------------------------------

PROFILE = "/api/v1/users/me/public-profile"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def me(client: TestClient, headers: dict[str, str]) -> dict:
    s = f"dra-ia-{random.randint(10000, 99999)}"
    assert client.patch(PROFILE, json={"slug": s}, headers=headers).status_code == 200
    user = client.get("/api/v1/users/me", headers=headers).json()
    with unsafe_session_without_tenant("test: find professional") as sess:
        prof = sess.scalars(select(Professional).where(Professional.slug == s)).one()
        return {"slug": s, "prof_id": prof.id, "clinic_id": user["clinic_id"]}


@pytest.fixture
def ai_clinic(me: dict):
    """Liga a IA na clínica do usuário de teste e devolve como estava no fim."""
    with unsafe_session_without_tenant("test: enable ai") as sess:
        clinic = sess.get(Clinic, me["clinic_id"])
        before = (clinic.assistant_ai_enabled, clinic.assistant_ai_monthly_cap)
        clinic.assistant_ai_enabled, clinic.assistant_ai_monthly_cap = True, 10_000
    yield me
    with unsafe_session_without_tenant("test: restore ai") as sess:
        clinic = sess.get(Clinic, me["clinic_id"])
        clinic.assistant_ai_enabled, clinic.assistant_ai_monthly_cap = before


@pytest.fixture
def pushes(monkeypatch) -> list:
    sent: list = []
    monkeypatch.setattr(public_agenda, "notify_new_question", lambda pid, text: sent.append(text))
    return sent


def _procedure(client: TestClient, headers: dict[str, str]) -> dict:
    r = client.post(
        "/api/v1/procedures",
        json={"name": "Peeling IA", "type": "SERVICE", "price": "180.00", "estimated_cost": "20.00"},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()


def _last_question(prof_id) -> AssistantQuestion:
    with tenant_session(prof_id) as sess:
        q = sess.scalars(
            select(AssistantQuestion)
            .where(AssistantQuestion.professional_id == prof_id)
            .order_by(AssistantQuestion.created_at.desc())
        ).first()
        sess.expunge(q)
        return q


def _post(client: TestClient, slug: str, text: str):
    return client.post(f"/api/v1/public/agenda/{slug}/assistant/questions", json={"text": text})


def test_ia_responde_com_o_cadastro_e_nao_incomoda_a_profissional(
    client, headers, ai_clinic, pushes, monkeypatch
) -> None:
    proc = _procedure(client, headers)
    fake = FakeProvider({"categoria": "preco", "resposta": "O Peeling IA custa R$ 180,00.", "procedimento_id": proc["id"]})
    monkeypatch.setattr(public_agenda, "_assistant_provider", lambda: fake)

    r = _post(client, ai_clinic["slug"], "quanto custa o peeling? meu zap 31 98765-4321")
    assert r.status_code == 201, r.text
    answer = r.json()["answer"]
    assert answer["text"] == "O Peeling IA custa R$ 180,00."
    assert answer["procedure_id"] == proc["id"]
    assert pushes == []

    q = _last_question(ai_clinic["prof_id"])
    assert q.status == "answered" and q.answer == answer["text"]
    assert str(q.answer_procedure_id) == proc["id"]
    assert q.tokens_in == 1200 and q.tokens_out == 60
    assert "98765" not in q.text  # mascarado antes da IA e do banco


def test_ia_inventando_preco_nao_chega_a_paciente(client, headers, ai_clinic, pushes, monkeypatch) -> None:
    _procedure(client, headers)
    fake = FakeProvider({"categoria": "preco", "resposta": "Hoje sai por R$ 99,00!", "procedimento_id": None})
    monkeypatch.setattr(public_agenda, "_assistant_provider", lambda: fake)

    r = _post(client, ai_clinic["slug"], "quanto custa o peeling?")
    assert r.status_code == 201 and r.json()["answer"] is None
    q = _last_question(ai_clinic["prof_id"])
    assert q.status == "rejected" and q.reject_reason == "numero_inventado" and q.answer is None
    assert len(pushes) == 1  # a profissional é avisada


def test_tema_sensivel_vai_para_a_profissional_sem_chamar_a_ia(client, ai_clinic, pushes, monkeypatch) -> None:
    fake = FakeProvider(_OK)
    monkeypatch.setattr(public_agenda, "_assistant_provider", lambda: fake)
    r = _post(client, ai_clinic["slug"], "Posso fazer peeling grávida?")
    assert r.json()["answer"] is None and fake.calls == 0
    assert _last_question(ai_clinic["prof_id"]).status == "sensitive"
    assert len(pushes) == 1


def test_clinica_sem_ia_segue_como_na_fase_1(client, me, pushes, monkeypatch) -> None:
    fake = FakeProvider(_OK)
    monkeypatch.setattr(public_agenda, "_assistant_provider", lambda: fake)
    r = _post(client, me["slug"], "quanto custa o peeling?")
    assert r.status_code == 201 and r.json() == {"ok": True, "answer": None}
    assert fake.calls == 0 and _last_question(me["prof_id"]).status is None


def test_teto_mensal_da_clinica_volta_para_os_botoes(client, ai_clinic, pushes, monkeypatch) -> None:
    with unsafe_session_without_tenant("test: cap zero") as sess:
        sess.get(Clinic, ai_clinic["clinic_id"]).assistant_ai_monthly_cap = 0
    fake = FakeProvider(_OK)
    monkeypatch.setattr(public_agenda, "_assistant_provider", lambda: fake)
    r = _post(client, ai_clinic["slug"], "quanto custa o peeling?")
    assert r.json()["answer"] is None and fake.calls == 0
    assert _last_question(ai_clinic["prof_id"]).status == "cap_reached"


def test_teto_conta_as_respostas_reais_do_mes(client, headers, ai_clinic, pushes, monkeypatch) -> None:
    """Com teto 1: a primeira responde, a segunda já cai nos botões.

    Prova que a visão de plataforma enxerga as linhas (RLS): sem a política
    platform_read o uso dava sempre 0 e o teto nunca disparava."""
    proc = _procedure(client, headers)
    fake = FakeProvider({"categoria": "preco", "resposta": "Custa R$ 180,00.", "procedimento_id": proc["id"]})
    monkeypatch.setattr(public_agenda, "_assistant_provider", lambda: fake)
    with unsafe_session_without_tenant("test: cap from usage") as sess:
        from app.repositories.assistant import clinic_ai_usage
        from app.services.assistant_ai_service import month_start_utc

        used = clinic_ai_usage(sess, ai_clinic["clinic_id"], month_start_utc("America/Sao_Paulo"))["answered"]
        sess.get(Clinic, ai_clinic["clinic_id"]).assistant_ai_monthly_cap = used + 1
    assert _post(client, ai_clinic["slug"], "quanto custa o peeling?").json()["answer"] is not None
    assert _post(client, ai_clinic["slug"], "e o peeling, quanto é?").json()["answer"] is None
    assert _last_question(ai_clinic["prof_id"]).status == "cap_reached"


def test_duvidas_com_mais_de_90_dias_sao_apagadas(client, me, pushes) -> None:
    old = datetime.now(UTC) - timedelta(days=91)
    with tenant_session(me["prof_id"]) as sess:
        sess.add(AssistantQuestion(professional_id=me["prof_id"], text="antiga", created_at=old))
    _post(client, me["slug"], "uma dúvida nova")
    with tenant_session(me["prof_id"]) as sess:
        left = sess.scalars(
            select(AssistantQuestion).where(
                AssistantQuestion.professional_id == me["prof_id"], AssistantQuestion.text == "antiga"
            )
        ).all()
    assert left == []


def test_painel_da_profissional_mostra_o_que_a_ia_respondeu(
    client, headers, ai_clinic, pushes, monkeypatch
) -> None:
    _procedure(client, headers)
    monkeypatch.setattr(
        public_agenda, "_assistant_provider",
        lambda: FakeProvider({"categoria": "logistica", "resposta": "Aceitamos Pix.", "procedimento_id": None}),
    )
    with unsafe_session_without_tenant("test: payment") as sess:
        sess.get(Professional, ai_clinic["prof_id"]).payment_methods = "Pix"
    _post(client, ai_clinic["slug"], "aceita pix?")
    listed = client.get("/api/v1/assistant/questions", headers=headers).json()
    mine = next(q for q in listed if q["text"] == "aceita pix?")
    assert mine["status"] == "answered" and mine["answer"] == "Aceitamos Pix."


# --- Super-admin ------------------------------------------------------------


def test_super_admin_liga_a_ia_ajusta_o_teto_e_ve_o_uso(client, headers, me, pushes, monkeypatch) -> None:
    url = f"/api/v1/super-admin/clinics/{me['clinic_id']}/assistant-ai"
    before = client.get(url, headers=headers).json()
    try:
        r = client.put(url, json={"enabled": True, "monthly_cap": 50}, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["enabled"] is True and r.json()["monthly_cap"] == 50

        monkeypatch.setattr(public_agenda, "_assistant_provider", lambda: FakeProvider(_OK))
        _post(client, me["slug"], "posso fazer grávida?")
        after = client.get(url, headers=headers).json()
        assert after["month_sensitive"] == before["month_sensitive"] + 1
    finally:
        client.put(
            url, json={"enabled": before["enabled"], "monthly_cap": before["monthly_cap"]}, headers=headers
        )


def test_super_admin_clinica_inexistente_404(client, headers) -> None:
    r = client.get(
        "/api/v1/super-admin/clinics/00000000-0000-0000-0000-00000000dead/assistant-ai", headers=headers
    )
    assert r.status_code == 404


def test_teto_invalido_422(client, headers, me) -> None:
    url = f"/api/v1/super-admin/clinics/{me['clinic_id']}/assistant-ai"
    assert client.put(url, json={"monthly_cap": -1}, headers=headers).status_code == 422
