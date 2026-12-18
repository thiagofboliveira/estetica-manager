"""Assistente da página pública, fase 1: dúvidas frequentes e dúvidas recebidas.

A parte pública (registrar dúvida e evento do chat) vive em
api/v1/public_agenda.py, junto das outras rotas públicas por slug.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.models.assistant import AssistantFaq
from app.repositories.assistant import (
    AssistantFaqRepository,
    AssistantQuestionRepository,
)
from app.repositories.procedure import ProcedureRepository
from app.schemas.assistant import AssistantQuestionOut, FaqCreate, FaqOut, FaqUpdate


class FaqNotFoundError(Exception):
    pass


class FaqProcedureNotFoundError(Exception):
    """procedure_id que não é desta profissional: tratado como inexistente (404, não 403)."""


class AssistantService:
    def __init__(
        self,
        faqs: AssistantFaqRepository,
        questions: AssistantQuestionRepository,
        procedures: ProcedureRepository,
    ) -> None:
        self._faqs = faqs
        self._questions = questions
        self._procedures = procedures

    def _check_procedure(self, procedure_id: UUID | None) -> None:
        if procedure_id is not None and self._procedures.get(procedure_id) is None:
            raise FaqProcedureNotFoundError()

    def list_faqs(self) -> list[FaqOut]:
        return [FaqOut.model_validate(f) for f in self._faqs.list_ordered()]

    def create_faq(self, dto: FaqCreate, *, clinic_id: UUID | None) -> FaqOut:
        self._check_procedure(dto.procedure_id)
        faq = self._faqs.add(
            AssistantFaq(
                clinic_id=clinic_id,
                procedure_id=dto.procedure_id,
                question=dto.question,
                answer=dto.answer,
                position=dto.position,
                is_active=dto.is_active,
            )
        )
        self._faqs.flush()
        return FaqOut.model_validate(faq)

    def update_faq(self, faq_id: UUID, dto: FaqUpdate) -> FaqOut:
        faq = self._faqs.get(faq_id)
        if faq is None:
            raise FaqNotFoundError()
        data = dto.model_dump(exclude_unset=True)
        if "procedure_id" in data:
            self._check_procedure(data["procedure_id"])
        for field, value in data.items():
            if value is None and field in {"question", "answer", "position", "is_active"}:
                continue  # obrigatórios: null não apaga
            setattr(faq, field, value)
        self._faqs.flush()
        return FaqOut.model_validate(faq)

    def delete_faq(self, faq_id: UUID) -> None:
        faq = self._faqs.get(faq_id)
        if faq is None:
            raise FaqNotFoundError()
        self._faqs.delete(faq)
        self._faqs.flush()

    def recent_questions(self, *, days: int = 30) -> list[AssistantQuestionOut]:
        since = datetime.now(UTC) - timedelta(days=days)
        return [AssistantQuestionOut.model_validate(q) for q in self._questions.list_since(since)]
