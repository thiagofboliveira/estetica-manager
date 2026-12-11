"""Épico A — "Modo Ocupado": mensagem pronta para colar no WhatsApp."""

from datetime import time

from app.domain.messaging.templates import build_free_slots_message


def test_um_horario_livre():
    msg = build_free_slots_message([time(14, 0)])
    assert msg == "Oi! Tenho horário livre hoje às 14h. Qual fica melhor pra você?"


def test_varios_horarios_livres_lista_corrida():
    msg = build_free_slots_message([time(14, 0), time(15, 30), time(16, 0)])
    assert (
        msg
        == "Oi! Tenho horário livre hoje às 14h, 15h30 e 16h. Qual fica melhor pra você?"
    )


def test_dia_dito_como_se_fala_amanha_nao_e_hoje():
    """N6 (revisão de 11/12): a aba Amanhã dizia "Tenho horário livre hoje"."""
    from datetime import date

    from app.domain.messaging.templates import day_label

    hoje = date(2026, 12, 10)  # quinta
    assert day_label(date(2026, 12, 10), hoje) == "hoje"
    assert day_label(date(2026, 12, 11), hoje) == "amanhã"
    assert day_label(date(2026, 12, 14), hoje) == "na segunda (14/12)"
    assert day_label(date(2026, 12, 12), hoje) == "no sábado (12/12)"
    msg = build_free_slots_message([time(9, 0)], label="amanhã")
    assert msg == "Oi! Tenho horário livre amanhã às 9h. Qual fica melhor pra você?"


def test_no_maximo_tres_opcoes_espalhadas_pelo_dia():
    """RA-10: 20 horários parecem agenda vazia; a cliente escolhe melhor entre 3."""
    from app.domain.messaging.templates import pick_options

    vinte = [time(8 + i // 2, 30 * (i % 2)) for i in range(20)]  # 8h, 8h30, ... 17h30
    opcoes = pick_options(vinte)
    assert opcoes == [time(8, 0), time(13, 0), time(17, 30)]  # manhã, tarde e fim do dia

    msg = build_free_slots_message(vinte)
    assert msg.startswith("Oi! Tenho horário livre hoje às 8h, 13h e 17h30.")
    assert "outros horários" in msg  # avisa que há mais, sem listar tudo
    assert msg.count("h") < 12

    # Com até 3, oferece todos e não promete "outros".
    assert pick_options([time(9), time(10)]) == [time(9), time(10)]
    assert "outros" not in build_free_slots_message([time(9), time(10), time(11)])
