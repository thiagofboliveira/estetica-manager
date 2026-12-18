"""Assistente da página pública — lado da profissional (fase 1).

Dúvidas frequentes que o chat mostra e dúvidas que as pacientes escreveram.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import AssistantSvc, CurrentUser
from app.schemas.assistant import AssistantQuestionOut, FaqCreate, FaqOut, FaqUpdate
from app.services.assistant_service import FaqNotFoundError, FaqProcedureNotFoundError

router = APIRouter(prefix="/assistant", tags=["assistant"])

_FAQ_NOT_FOUND = "Dúvida frequente não encontrada"
_PROCEDURE_NOT_FOUND = "Procedimento não encontrado"


@router.get("/faqs", response_model=list[FaqOut])
def list_faqs(svc: AssistantSvc) -> list[FaqOut]:
    return svc.list_faqs()


@router.post("/faqs", response_model=FaqOut, status_code=status.HTTP_201_CREATED)
def create_faq(payload: FaqCreate, svc: AssistantSvc, current_user: CurrentUser) -> FaqOut:
    try:
        return svc.create_faq(payload, clinic_id=current_user.clinic_id)
    except FaqProcedureNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=_PROCEDURE_NOT_FOUND) from None


@router.put("/faqs/{faq_id}", response_model=FaqOut)
def update_faq(faq_id: UUID, payload: FaqUpdate, svc: AssistantSvc) -> FaqOut:
    try:
        return svc.update_faq(faq_id, payload)
    except FaqNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=_FAQ_NOT_FOUND) from None
    except FaqProcedureNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=_PROCEDURE_NOT_FOUND) from None


@router.delete("/faqs/{faq_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faq(faq_id: UUID, svc: AssistantSvc) -> None:
    try:
        svc.delete_faq(faq_id)
    except FaqNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=_FAQ_NOT_FOUND) from None


@router.get("/questions", response_model=list[AssistantQuestionOut])
def recent_questions(
    svc: AssistantSvc, days: int = Query(default=30, ge=1, le=90)
) -> list[AssistantQuestionOut]:
    """Dúvidas que as pacientes escreveram no chat: viram dúvida frequente nova."""
    return svc.recent_questions(days=days)
