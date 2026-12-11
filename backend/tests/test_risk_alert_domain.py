"""Regra do alerta clínico da anamnese (domínio puro) e a correção das fichas antigas."""

import pytest

from app.domain.anamnesis.risk import answer_label, is_triggered, risk_alert_text


@pytest.mark.parametrize(
    "answer,label",
    [("yes", "Sim"), ("SIM", "Sim"), (True, "Sim"), ("1", "Sim"), ("no", "Não"), ("não", "Não"),
     ("nao", "Não"), ("0", "Não"), ("Látex", "Látex"), ("  Penicilina ", "Penicilina")],
)
def test_resposta_em_portugues(answer: object, label: str) -> None:
    assert answer_label(answer) == label


def test_gatilho_padrao_e_sim() -> None:
    assert is_triggered(None, "yes") and is_triggered("", "sim") and is_triggered("yes", "1")
    assert not is_triggered(None, "no")


def test_gatilho_nao_dispara_com_sim() -> None:
    assert is_triggered("no", "não") and is_triggered("não", "0")
    assert not is_triggered("no", "yes")


def test_gatilho_de_texto_exato() -> None:
    assert is_triggered("látex", "Látex")
    assert not is_triggered("látex", "poeira")


def test_gatilho_so_aceita_1_e_0_como_resposta_nao_como_gatilho() -> None:
    """Comportamento original preservado: "1" e "0" são respostas válidas, mas "yes" não vira gatilho "1"."""
    assert is_triggered("yes", "1")
    assert not is_triggered("1", "yes")  # gatilho "1" só casa com resposta exatamente igual
    assert is_triggered("1", "1")


def test_texto_do_alerta_leva_a_resposta() -> None:
    assert risk_alert_text("Possui alergia?", None, "yes") == "Possui alergia?: Sim"
    assert risk_alert_text("Qual alergia?", "látex", "Látex") == "Qual alergia?: Látex"
    assert risk_alert_text("Possui alergia?", None, "no") is None
    assert risk_alert_text("Possui alergia?", None, None) is None
