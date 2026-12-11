"""Alerta clínico da anamnese (PURO: sem banco, sem I/O).

Uma pergunta marcada como de risco dispara o alerta quando a resposta bate com o gatilho
(`risk_trigger_value`, padrão "sim"). O alerta guarda a PERGUNTA E A RESPOSTA
("Possui alergia?: Sim"): a pergunta sozinha não diz o que a paciente declarou.
"""

# Respostas aceitas como sim/não ("1" e "0" vêm de formulários antigos).
YES = ("yes", "true", "sim", "1")
NO = ("no", "false", "não", "nao", "0")
# Gatilhos configuráveis: o mesmo, sem "1" e "0" (comportamento original, preservado).
TRIGGER_YES = ("yes", "true", "sim")
TRIGGER_NO = ("no", "false", "não", "nao")


def answer_label(answer: object) -> str:
    """Resposta em português para exibir: yes/no viram Sim/Não; texto segue como veio."""
    key = str(answer).lower().strip()
    if key in YES:
        return "Sim"
    if key in NO:
        return "Não"
    return str(answer).strip()


def is_triggered(trigger_value: str | None, answer: object) -> bool:
    """A resposta dispara o alerta da pergunta?"""
    trigger = (trigger_value or "yes").lower().strip()
    key = str(answer).lower().strip()
    if trigger in TRIGGER_YES and key in YES:
        return True
    if trigger in TRIGGER_NO and key in NO:
        return True
    return bool(trigger) and trigger == key


def risk_alert_text(title: str, trigger_value: str | None, answer: object) -> str | None:
    """"Título: resposta" se a resposta dispara o alerta; senão None."""
    if answer is None or not is_triggered(trigger_value, answer):
        return None
    return f"{title}: {answer_label(answer)}"
