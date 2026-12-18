"""Templates de Mensagens para Canais Externos (WhatsApp) (EPIC-S2-02, TASK-BACK-S2-08)."""

from datetime import date, time
from urllib.parse import quote


def _format_time(t: time) -> str:
    return f"{t.hour}h" if t.minute == 0 else f"{t.hour}h{t.minute:02d}"


# Nome de reserva sem cadastro: "Oi Contato!" soaria como robô.
_PLACEHOLDER_NAMES = {"contato novo", "paciente", "cliente"}


def _greeting(patient_name: str | None) -> str:
    name = (patient_name or "").strip()
    if not name or name.lower() in _PLACEHOLDER_NAMES:
        return "Oi!"
    return f"Oi {name.split()[0]}!"


def build_confirmation_message(
    patient_name: str,
    procedure_name: str,
    scheduled_time: str,
    confirm_url: str | None = None,
    day: str = "amanhã",
) -> str:
    """Monta a mensagem de confirmação de agendamento D-1.

    Com `confirm_url` (PV-01), a paciente confirma num toque pelo link e a
    agenda registra sozinha; sem ele, segue o texto antigo de resposta manual.
    """
    lead = f"{_greeting(patient_name)} 😊 Lembrete da sua sessão de {procedure_name} {day} às {scheduled_time}."
    if confirm_url:
        return f"{lead} Confirme sua presença por aqui: {confirm_url} 💜"
    return f"{lead} Posso confirmar? 💜"


def build_reschedule_message(
    patient_name: str,
    procedure_name: str,
    scheduled_time: str,
    day: str,
    confirm_url: str | None = None,
) -> str:
    """Aviso de remarcação: diz o novo dia e horário e já pede a confirmação.

    Com `confirm_url` a paciente confirma num toque; sem ele, responde no WhatsApp.
    """
    lead = (
        f"{_greeting(patient_name)} 😊 Sua sessão de {procedure_name} foi remarcada "
        f"para {day} às {scheduled_time}."
    )
    if confirm_url:
        return f"{lead} Confirme sua presença por aqui: {confirm_url} 💜"
    return f"{lead} Pode confirmar pra mim? 💜"


def build_reminder_message(
    patient_name: str, procedure_name: str, scheduled_time: str, day: str
) -> str:
    """Lembrete para quem já confirmou presença (sem pedir confirmação de novo)."""
    return (
        f"{_greeting(patient_name)} 😊 Passando para lembrar da sua sessão de {procedure_name} "
        f"{day} às {scheduled_time}. Te espero! 💜"
    )


_WEEKDAYS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")


def day_label(day: date, today: date) -> str:
    """"hoje", "amanhã" ou "na quinta (12/12)": o dia do horário oferecido, dito como se fala."""
    delta = (day - today).days
    if delta == 0:
        return "hoje"
    if delta == 1:
        return "amanhã"
    return f"{'no' if day.weekday() >= 5 else 'na'} {_WEEKDAYS[day.weekday()]} ({day.day:02d}/{day.month:02d})"


def pick_options(slots: list[time], max_options: int = 3) -> list[time]:
    """Até `max_options` horários espalhados pelo dia (primeiro, meio e último).

    Uma lista de 20 horários parece agenda vazia e a cliente não escolhe; 3 opções
    (manhã, tarde e fim do dia) fecham mais rápido. Com poucos horários, oferece todos.
    """
    if len(slots) <= max_options:
        return list(slots)
    last = len(slots) - 1
    idx = sorted({round(i * last / (max_options - 1)) for i in range(max_options)})
    return [slots[i] for i in idx]


def build_free_slots_message(slots: list[time], label: str = "hoje", max_options: int = 3) -> str:
    """Épico A — "Modo Ocupado": texto pronto pra colar no WhatsApp com até 3 horários
    livres do dia, em lista corrida ("14h, 15h30 e 16h")."""
    options = pick_options(slots, max_options)
    formatted = [_format_time(s) for s in options]
    if len(formatted) == 1:
        joined = formatted[0]
    else:
        joined = ", ".join(formatted[:-1]) + f" e {formatted[-1]}"
    message = f"Oi! Tenho horário livre {label} às {joined}. Qual fica melhor pra você?"
    if len(options) < len(slots):
        message += " Se nenhum servir, tenho outros horários também."
    return message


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
