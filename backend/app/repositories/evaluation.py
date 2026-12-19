"""Repositórios da ficha de avaliação (EV-01)."""

from uuid import UUID

from sqlalchemy import func, select, text, update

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

    def lock_seed(self) -> None:
        """Serializa o seed da ficha padrão por profissional (evita duplicar
        quando duas primeiras chamadas chegam juntas). Some no fim da transação."""
        if self._session.get_bind().dialect.name == "postgresql":
            self._session.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:k))"),
                {"k": f"evaluation_seed:{self._professional_id}"},
            )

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

    def delete_for_patient(self, patient_id: UUID) -> None:
        for evaluation in self.list_by_patient(patient_id):
            self._session.delete(evaluation)
        self._session.flush()

    def list_by_patient(self, patient_id: UUID) -> list[Evaluation]:
        stmt = (
            self._scoped()
            .where(Evaluation.patient_id == patient_id)
            .order_by(Evaluation.evaluated_at.desc())
        )
        return list(self._session.scalars(stmt))
