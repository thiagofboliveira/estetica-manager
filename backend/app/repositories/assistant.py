from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.assistant import AssistantFaq, AssistantQuestion
from app.repositories.base import TenantRepository


class AssistantFaqRepository(TenantRepository[AssistantFaq]):
    model = AssistantFaq

    def list_ordered(self, *, only_active: bool = False) -> list[AssistantFaq]:
        stmt = self._scoped()
        if only_active:
            stmt = stmt.where(AssistantFaq.is_active.is_(True))
        stmt = stmt.order_by(AssistantFaq.position.asc(), AssistantFaq.created_at.asc())
        return list(self._session.scalars(stmt))


class AssistantQuestionRepository(TenantRepository[AssistantQuestion]):
    model = AssistantQuestion

    def list_since(self, since: datetime, *, limit: int = 100) -> list[AssistantQuestion]:
        stmt = (
            self._scoped()
            .where(AssistantQuestion.created_at >= since)
            .order_by(AssistantQuestion.created_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt))

    def purge_older_than(self, cutoff: datetime) -> int:
        """Retenção (AST-S4): apaga as dúvidas desta profissional antes do corte."""
        stmt = delete(AssistantQuestion).where(
            AssistantQuestion.professional_id == self._professional_id,
            AssistantQuestion.created_at < cutoff,
        )
        return self._session.execute(stmt).rowcount or 0


def clinic_ai_usage(session: Session, clinic_id: UUID, since: datetime) -> dict[str, int]:
    """Uso da IA da clínica desde `since`, somando todas as profissionais dela.

    Leitura de plataforma (teto mensal e painel super-admin): recebe uma sessão
    de sistema e filtra pela clínica, nunca pelo que vem da paciente."""
    stmt = (
        select(
            AssistantQuestion.status,
            func.count(),
            func.coalesce(func.sum(AssistantQuestion.tokens_in), 0),
            func.coalesce(func.sum(AssistantQuestion.tokens_out), 0),
        )
        .where(AssistantQuestion.clinic_id == clinic_id, AssistantQuestion.created_at >= since)
        .group_by(AssistantQuestion.status)
    )
    usage = {"answered": 0, "not_answered": 0, "sensitive": 0, "tokens_in": 0, "tokens_out": 0}
    for status, count, tin, tout in session.execute(stmt):
        if status == "answered":
            usage["answered"] += count
        elif status == "sensitive":
            usage["sensitive"] += count
        elif status in ("not_found", "rejected", "error"):
            usage["not_answered"] += count
        usage["tokens_in"] += int(tin)
        usage["tokens_out"] += int(tout)
    return usage

