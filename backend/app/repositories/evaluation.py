"""Repositórios da ficha de avaliação (EV-01)."""

from uuid import UUID

from sqlalchemy import func, select, update

from app.models.evaluation import Evaluation, EvaluationQuestion
from app.repositories.base import TenantRepository


class EvaluationQuestionRepository(TenantRepository[EvaluationQuestion]):
    model = EvaluationQuestion

    def list_all(self, *, active_only: bool = True) -> list[EvaluationQuestion]:
        stmt = self._scoped()
        if active_only:
            stmt = stmt.where(EvaluationQuestion.is_active.is_(True))
        stmt = stmt.order_by(
            EvaluationQuestion.order_index.asc(), EvaluationQuestion.created_at.asc()
        )
        return list(self._session.scalars(stmt))

    def count_all(self) -> int:
        stmt = select(func.count()).select_from(self._scoped().subquery())
        return int(self._session.scalar(stmt) or 0)

    def reorder(self, items: list[tuple[UUID, int]]) -> None:
        for q_id, order_idx in items:
            self._session.execute(
                update(EvaluationQuestion)
                .where(
                    EvaluationQuestion.id == q_id,
                    EvaluationQuestion.professional_id == self._professional_id,
                )
                .values(order_index=order_idx)
            )


class EvaluationRepository(TenantRepository[Evaluation]):
    model = Evaluation

    def list_by_patient(self, patient_id: UUID) -> list[Evaluation]:
        stmt = (
            self._scoped()
            .where(Evaluation.patient_id == patient_id)
            .order_by(Evaluation.evaluated_at.desc())
        )
        return list(self._session.scalars(stmt))
