"""Ficha de avaliação preenchida pela profissional (EV-01).

Cobre a ficha padrão editável, o registro por paciente e data (com cópia do
enunciado), as validações de resposta e o isolamento real entre profissionais
no Postgres (RLS + repositório). Dado de saúde: 404, nunca 403.
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.session import tenant_session, unsafe_session_without_tenant
from app.main import app
from app.models.clinic import Clinic
from app.models.evaluation import Evaluation, EvaluationFieldType, EvaluationQuestion
from app.models.patient import Patient
from app.models.professional import Professional
from app.models.user import User

BASE = "/api/v1/evaluations"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    token = client.post("/dev/login").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def patient_id(client: TestClient, headers: dict[str, str]) -> str:
    r = client.post(
        "/api/v1/patients",
        json={"name": f"Avaliada {uuid.uuid4().hex[:6]}"},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _form(client: TestClient, headers: dict[str, str]) -> dict[str, dict]:
    r = client.get(f"{BASE}/form", headers=headers)
    assert r.status_code == 200, r.text
    return {q["title"]: q for q in r.json()["questions"]}


def test_ficha_padrao_vem_da_ficha_de_papel(client, headers) -> None:
    form = _form(client, headers)
    assert form["Fototipo (Fitzpatrick)"]["options"] == [
        "Tipo I", "Tipo II", "Tipo III", "Tipo IV", "Tipo V", "Tipo VI",
    ]
    assert form["Discromias e manchas"]["field_type"] == "multi_select"
    assert form["Observações da avaliação"]["field_type"] == "long_text"
    assert "Restrições e cuidados pós-sessão" in form
    # Idempotente: pedir de novo não duplica a ficha padrão.
    assert len(_form(client, headers)) == len(form)


def test_registra_avaliacao_e_historico_por_data(client, headers, patient_id) -> None:
    form = _form(client, headers)
    r = client.post(
        BASE,
        json={
            "patient_id": patient_id,
            "evaluated_at": "2026-12-01T13:00:00Z",
            "answers": {
                form["Fototipo (Fitzpatrick)"]["id"]: "Tipo III",
                form["Discromias e manchas"]["id"]: ["Melasma", "Efélides"],
                form["Observações da avaliação"]["id"]: "Pele sensível na região malar",
            },
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text
    first = r.json()
    values = {a["title"]: a["value"] for a in first["answers"]}
    assert values["Fototipo (Fitzpatrick)"] == "Tipo III"
    assert values["Discromias e manchas"] == ["Melasma", "Efélides"]
    assert "Tipo cutâneo (biotipo)" not in values  # em branco não vira resposta

    second = client.post(
        BASE,
        json={"patient_id": patient_id, "evaluated_at": "2026-12-15T13:00:00Z", "answers": {}},
        headers=headers,
    ).json()

    history = client.get(f"{BASE}/patient/{patient_id}", headers=headers).json()
    assert [e["id"] for e in history] == [second["id"], first["id"]]  # mais recente primeiro


def test_editar_a_ficha_nao_reescreve_avaliacao_antiga(client, headers, patient_id) -> None:
    created = client.post(
        f"{BASE}/questions",
        json={
            "section": "Seção de teste",
            "title": f"Pergunta {uuid.uuid4().hex[:6]}",
            "field_type": "text",
        },
        headers=headers,
    ).json()
    ev = client.post(
        BASE,
        json={"patient_id": patient_id, "answers": {created["id"]: "resposta original"}},
        headers=headers,
    ).json()
    old_title = created["title"]

    client.put(f"{BASE}/questions/{created['id']}", json={"title": "Título novo"}, headers=headers)
    assert client.delete(f"{BASE}/questions/{created['id']}", headers=headers).status_code == 204

    again = client.get(f"{BASE}/{ev['id']}", headers=headers).json()
    assert [(a["title"], a["value"]) for a in again["answers"]] == [(old_title, "resposta original")]


def test_editar_avaliacao_preserva_resposta_de_pergunta_desativada(
    client, headers, patient_id
) -> None:
    q = client.post(
        f"{BASE}/questions",
        json={"section": "Seção de teste", "title": f"Ativa {uuid.uuid4().hex[:6]}", "field_type": "text"},
        headers=headers,
    ).json()
    ev = client.post(
        BASE, json={"patient_id": patient_id, "answers": {q["id"]: "guardar"}}, headers=headers
    ).json()
    client.put(f"{BASE}/questions/{q['id']}", json={"is_active": False}, headers=headers)

    r = client.put(f"{BASE}/{ev['id']}", json={"answers": {}}, headers=headers)
    assert r.status_code == 200, r.text
    assert [a["value"] for a in r.json()["answers"]] == ["guardar"]


@pytest.mark.parametrize(
    ("title", "value"),
    [
        ("Fototipo (Fitzpatrick)", "Tipo IX"),  # fora das opções
        ("Fototipo (Fitzpatrick)", ["Tipo I"]),  # lista em campo de escolha única
        ("Discromias e manchas", "Melasma"),  # texto em campo de múltipla escolha
        ("Discromias e manchas", ["Inventada"]),  # opção inexistente
    ],
)
def test_resposta_invalida_vira_422(client, headers, patient_id, title, value) -> None:
    qid = _form(client, headers)[title]["id"]
    r = client.post(
        BASE, json={"patient_id": patient_id, "answers": {qid: value}}, headers=headers
    )
    assert r.status_code == 422, r.text


def test_pergunta_obrigatoria_e_pergunta_inexistente(client, headers, patient_id) -> None:
    q = client.post(
        f"{BASE}/questions",
        json={
            "section": "Seção de teste",
            "title": f"Obrigatória {uuid.uuid4().hex[:6]}",
            "field_type": "text",
            "is_required": True,
        },
        headers=headers,
    ).json()
    r = client.post(BASE, json={"patient_id": patient_id, "answers": {}}, headers=headers)
    assert r.status_code == 422 and "Preencha" in r.json()["detail"]

    r = client.post(
        BASE,
        json={"patient_id": patient_id, "answers": {q["id"]: "ok", str(uuid.uuid4()): "x"}},
        headers=headers,
    )
    assert r.status_code == 422
    client.delete(f"{BASE}/questions/{q['id']}", headers=headers)


def test_pergunta_de_escolha_exige_duas_opcoes(client, headers) -> None:
    r = client.post(
        f"{BASE}/questions",
        json={"section": "Seção", "title": "Escolha", "field_type": "select", "options": ["Só uma"]},
        headers=headers,
    )
    assert r.status_code == 422


def test_paciente_inexistente_404(client, headers) -> None:
    r = client.post(BASE, json={"patient_id": str(uuid.uuid4()), "answers": {}}, headers=headers)
    assert r.status_code == 404
    assert client.get(f"{BASE}/patient/{uuid.uuid4()}", headers=headers).status_code == 404


def test_professional_id_no_corpo_e_recusado(client, headers, patient_id) -> None:
    r = client.post(
        BASE,
        json={"patient_id": patient_id, "answers": {}, "professional_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert r.status_code == 422


def _outra_profissional() -> uuid.UUID:
    pid, cid = uuid.uuid4(), uuid.uuid4()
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


def test_avaliacao_de_outra_profissional_e_invisivel_e_intocavel(
    client, headers
) -> None:
    """Isolamento real no Postgres: A não vê, não lê, não edita e não apaga o de B."""
    other = _outra_profissional()
    with tenant_session(other) as s:
        patient = Patient(professional_id=other, name="Paciente de B")
        s.add(patient)
        s.flush()
        question = EvaluationQuestion(
            professional_id=other,
            section="Seção B",
            title="Pergunta secreta de B",
            field_type=EvaluationFieldType.TEXT.value,
        )
        s.add(question)
        evaluation = Evaluation(
            professional_id=other,
            patient_id=patient.id,
            evaluated_at="2026-12-01T10:00:00+00:00",
            answers=[{"title": "x", "value": "segredo"}],
        )
        s.add(evaluation)
        s.flush()
        patient_id, question_id, evaluation_id = patient.id, question.id, evaluation.id

    titles = {q["title"] for q in client.get(f"{BASE}/form?include_inactive=true", headers=headers).json()["questions"]}
    assert "Pergunta secreta de B" not in titles

    assert client.get(f"{BASE}/{evaluation_id}", headers=headers).status_code == 404
    assert client.put(f"{BASE}/{evaluation_id}", json={"answers": {}}, headers=headers).status_code == 404
    assert client.delete(f"{BASE}/{evaluation_id}", headers=headers).status_code == 404
    assert client.get(f"{BASE}/patient/{patient_id}", headers=headers).status_code == 404
    assert client.put(f"{BASE}/questions/{question_id}", json={"title": "invadido"}, headers=headers).status_code == 404
    assert client.delete(f"{BASE}/questions/{question_id}", headers=headers).status_code == 404
    r = client.post(BASE, json={"patient_id": str(patient_id), "answers": {}}, headers=headers)
    assert r.status_code == 404  # paciente de B não existe para A

    with tenant_session(other) as s:
        assert s.get(Evaluation, evaluation_id).answers == [{"title": "x", "value": "segredo"}]
        assert s.get(EvaluationQuestion, question_id).title == "Pergunta secreta de B"


def test_anonimizar_apaga_avaliacoes_e_exportar_inclui(client, headers, patient_id) -> None:
    qid = _form(client, headers)["Fototipo (Fitzpatrick)"]["id"]
    client.post(BASE, json={"patient_id": patient_id, "answers": {qid: "Tipo II"}}, headers=headers)

    exported = client.get(f"/api/v1/patients/{patient_id}/export", headers=headers).json()
    assert [a["value"] for a in exported["evaluations"][0]["answers"]] == ["Tipo II"]

    assert client.post(f"/api/v1/patients/{patient_id}/anonymize", headers=headers).status_code == 200
    with tenant_session(uuid.UUID("00000000-0000-0000-0000-000000000001")) as s:
        left = s.query(Evaluation).filter(Evaluation.patient_id == uuid.UUID(patient_id)).count()  # noqa: TID251
    assert left == 0


def test_data_futura_e_recusada(client, headers, patient_id) -> None:
    r = client.post(
        BASE,
        json={"patient_id": patient_id, "evaluated_at": "2099-01-01T12:00:00Z", "answers": {}},
        headers=headers,
    )
    assert r.status_code == 422


def test_tornar_pergunta_obrigatoria_exige_resposta_ao_editar_avaliacao_antiga(
    client, headers, patient_id
) -> None:
    ev = client.post(BASE, json={"patient_id": patient_id, "answers": {}}, headers=headers).json()
    q = client.post(
        f"{BASE}/questions",
        json={"section": "Seção de teste", "title": f"Nova {uuid.uuid4().hex[:6]}", "field_type": "text", "is_required": True},
        headers=headers,
    ).json()
    assert client.put(f"{BASE}/{ev['id']}", json={"answers": {}}, headers=headers).status_code == 422
    assert client.put(f"{BASE}/{ev['id']}", json={"answers": {q["id"]: "ok"}}, headers=headers).status_code == 200
    client.delete(f"{BASE}/questions/{q['id']}", headers=headers)


def test_assistente_de_ia_nao_toca_na_avaliacao() -> None:
    """Dado de saúde: nada do assistente (serviços, domínio, repositórios) pode ler avaliações."""
    import pathlib

    root = pathlib.Path(__file__).parent.parent / "app"
    files = [
        *root.rglob("*assistant*.py"),
        *(root / "domain" / "assistant").rglob("*.py"),
    ]
    assert files
    for f in files:
        text = f.read_text(encoding="utf-8").lower()
        assert "evaluation" not in text, f"{f.name} referencia avaliações (dado de saúde)"
