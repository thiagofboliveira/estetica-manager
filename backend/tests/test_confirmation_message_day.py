"""Mensagem de confirmação para qualquer dia (não só amanhã) e lembrete para quem já confirmou."""

from datetime import date

from app.domain.messaging.templates import (
    build_confirmation_message,
    build_reminder_message,
    day_label,
)


def test_padrao_continua_amanha() -> None:
    msg = build_confirmation_message("Maria Clara", "Limpeza", "14:30")
    assert "de Limpeza amanhã às 14:30" in msg


def test_dia_informado_entra_na_mensagem() -> None:
    day = day_label(date(2026, 12, 17), today=date(2026, 12, 12))
    msg = build_confirmation_message("Maria Clara", "Limpeza", "10:00", "https://x/confirmar/t", day=day)
    assert "de Limpeza na quinta (17/12) às 10:00" in msg
    assert "https://x/confirmar/t" in msg


def test_lembrete_nao_pede_confirmacao() -> None:
    msg = build_reminder_message("Maria Clara", "Limpeza", "10:00", "hoje")
    assert msg.startswith("Oi Maria!")
    assert "de Limpeza hoje às 10:00" in msg
    assert "confirm" not in msg.lower()


def test_contato_sem_nome_nao_vira_oi_contato() -> None:
    assert build_confirmation_message("Contato novo", "Limpeza", "10:00").startswith("Oi! 😊")
    assert build_reminder_message("", "Limpeza", "10:00", "hoje").startswith("Oi! 😊")
