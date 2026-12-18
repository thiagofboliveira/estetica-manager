from datetime import datetime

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
