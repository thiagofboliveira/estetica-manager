"""Templates de Mensagens para Canais Externos (WhatsApp) (EPIC-S2-02, TASK-BACK-S2-08)."""

from datetime import time
from urllib.parse import quote


def _format_time(t: time) -> str:
    return f"{t.hour}h" if t.minute == 0 else f"{t.hour}h{t.minute:02d}"


def build_confirmation_message(
    patient_name: str,
    procedure_name: str,
    scheduled_time: str,
    confirm_url: str | None = None,
) -> str:
    """Monta a mensagem de confirmação de agendamento D-1.

    Com `confirm_url` (PV-01), a paciente confirma num toque pelo link e a
    agenda registra sozinha; sem ele, segue o texto antigo de resposta manual.
    """
    first_name = patient_name.strip().split()[0] if patient_name else ""
    lead = f"Oi {first_name}! 😊 Lembrete da sua sessão de {procedure_name} amanhã às {scheduled_time}."
    if confirm_url:
        return f"{lead} Confirme sua presença por aqui: {confirm_url} 💜"
    return f"{lead} Posso confirmar? 💜"


def build_free_slots_message(slots: list[time]) -> str:
    """Épico A — "Modo Ocupado": texto pronto pra colar no WhatsApp com
    os horários livres do dia, em lista corrida ("14h, 15h30 e 16h")."""
    formatted = [_format_time(s) for s in slots]
    if len(formatted) == 1:
        joined = formatted[0]
    else:
        joined = ", ".join(formatted[:-1]) + f" e {formatted[-1]}"
    return f"Oi! Tenho horário livre hoje às {joined}. Qual fica melhor pra você?"


def build_whatsapp_link(phone: str | None, message: str) -> str | None:
    """Gera link wa.me pronto para abertura no navegador/app."""
    if not phone:
        return None
    clean_digits = "".join(filter(str.isdigit, phone))
    if not clean_digits:
        return None
    # Adiciona DDI 55 caso venha com 10 ou 11 dígitos
    if len(clean_digits) in (10, 11):
        clean_digits = f"55{clean_digits}"
    encoded = quote(message)
    return f"https://wa.me/{clean_digits}?text={encoded}"


def build_receipt_message(
    patient_name: str,
    procedure_names: list[str],
    amount_brl: str,
    payment_label: str,
) -> str:
    """Recibo para a cliente, depois que o pagamento foi recebido."""
    first_name = patient_name.strip().split()[0] if patient_name else ""
    greeting = f"Oi {first_name}!" if first_name else "Olá!"
    items = "\n".join(f"• {name}" for name in procedure_names)
    return (
        f"{greeting} Obrigada pela confiança! ✨\n"
        f"Recibo do seu atendimento:\n{items}\n"
        f"Valor: {amount_brl}\n"
        f"Pagamento: {payment_label}"
    )


def build_charge_message(
    patient_name: str,
    procedure_names: list[str],
    amount_brl: str,
    pix_payload: str,
) -> str:
    """Cobrança por Pix: o "copia e cola" vai sozinho na última linha, fácil de copiar."""
    first_name = patient_name.strip().split()[0] if patient_name else ""
    greeting = f"Oi {first_name}!" if first_name else "Olá!"
    items = ", ".join(procedure_names)
    return (
        f"{greeting} Segue o Pix do seu atendimento ({items}): {amount_brl}.\n"
        f"Pix copia e cola:\n{pix_payload}"
    )
