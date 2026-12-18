"""Resposta da IA ao texto livre do chat da página pública (DEC-08).

Ordem, da mais barata para a mais cara, e cada passo pode encerrar:
1. clínica sem IA ligada ou sem chave → ``off`` (chat da fase 1);
2. teto do mês atingido → ``cap_reached``;
3. tema sensível (lista fixa) → ``sensitive``, sem chamar o modelo;
4. modelo (uma chamada, conteúdo da clínica no contexto);
5. validação da saída → ``answered``, ``not_found`` ou ``rejected``.
Erro do provedor (timeout, limite, fora do ar) → ``error``. Só ``answered``
mostra texto da IA; todos os outros caem em "anotei e avisei a profissional".
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from app.core.tz import today_in_timezone
from app.domain.assistant.agent import (
    AgentAnswer,
    ClinicCtx,
    build_system_prompt,
    build_user_message,
    parse_answer,
)
from app.domain.assistant.sensitive import sensitive_topic
from app.services.ai_providers import JsonChatProvider

logger = logging.getLogger(__name__)

MAX_OUTPUT_TOKENS = 400


@dataclass(frozen=True)
class AiOutcome:
    status: str
    answer: AgentAnswer | None = None
    reject_reason: str | None = None
    tokens_in: int = 0
    tokens_out: int = 0

    @property
    def answered(self) -> bool:
        return self.status == "answered" and self.answer is not None


def month_start_utc(tz_name: str) -> datetime:
    """Primeiro instante do mês no fuso da profissional (I4), em UTC."""
    first = today_in_timezone(tz_name).replace(day=1)
    return datetime.combine(first, time.min, tzinfo=ZoneInfo(tz_name)).astimezone(UTC)


def answer_question(
    question: str,
    ctx: ClinicCtx,
    *,
    enabled: bool,
    monthly_cap: int,
    used_this_month: int,
    provider: JsonChatProvider | None,
) -> AiOutcome:
    if not enabled or provider is None:
        return AiOutcome(status="off")
    if used_this_month >= monthly_cap:
        return AiOutcome(status="cap_reached")
    topic = sensitive_topic(question)
    if topic is not None:
        return AiOutcome(status="sensitive", reject_reason=topic)

    try:
        result = provider.chat_json(
            system=build_system_prompt(ctx),
            user=build_user_message(question),
            max_tokens=MAX_OUTPUT_TOKENS,
        )
    except Exception:
        # A página nunca quebra por causa da IA: cai no "avisei a profissional".
        logger.warning("assistente: provedor de IA falhou", exc_info=True)
        return AiOutcome(status="error")

    answer, reason = parse_answer(result.text, ctx)
    usage = {"tokens_in": result.tokens_in, "tokens_out": result.tokens_out}
    if answer is None:
        return AiOutcome(status="rejected", reject_reason=reason, **usage)
    if not answer.answered:
        return AiOutcome(status="not_found", answer=answer, **usage)
    return AiOutcome(status="answered", answer=answer, **usage)
