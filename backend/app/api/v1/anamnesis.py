"""Endpoints autenticados para Gestão da Anamnese (AN-05)."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import AnamnesisSvc
from app.schemas.anamnesis import (
    AnamnesisQuestionCreate,
    AnamnesisQuestionOut,
    AnamnesisQuestionUpdate,
    AnamnesisReorderQuestionsInput,
    AnamnesisSubmissionListOut,
    AnamnesisSubmissionOut,
    AnamnesisTemplateOut,
    AnamnesisTemplateUpdate,
    SubmissionPatientLinkIn,
)
from app.services.anamnesis_service import (
    AnamnesisNotFoundError,
    AnamnesisQuestionNotFoundError,
    PatientNotFoundError,
    SubmissionNotFoundError,
)

router = APIRouter(prefix="/anamnesis", tags=["anamnesis"])


@router.get("/template", response_model=AnamnesisTemplateOut)
def get_template(svc: AnamnesisSvc) -> AnamnesisTemplateOut:
    """Retorna o template ativo com todas as perguntas estruturadas."""
    template = svc.get_or_create_default_template()
    return AnamnesisTemplateOut.model_validate(template)


@router.put("/template", response_model=AnamnesisTemplateOut)
def update_template(
    payload: AnamnesisTemplateUpdate, svc: AnamnesisSvc
) -> AnamnesisTemplateOut:
    """Atualiza configurações do template de anamnese."""
    template = svc.get_or_create_default_template()
    try:
        updated = svc.update_template(template.id, payload)
        return AnamnesisTemplateOut.model_validate(updated)
    except AnamnesisNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post(
    "/questions",
    response_model=AnamnesisQuestionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    payload: AnamnesisQuestionCreate, svc: AnamnesisSvc
) -> AnamnesisQuestionOut:
    """Adiciona uma nova pergunta ao template ativo."""
    template = svc.get_or_create_default_template()
    try:
        q = svc.create_question(template.id, payload)
        return AnamnesisQuestionOut.model_validate(q)
    except AnamnesisNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.put("/questions/{question_id}", response_model=AnamnesisQuestionOut)
def update_question(
    question_id: UUID, payload: AnamnesisQuestionUpdate, svc: AnamnesisSvc
) -> AnamnesisQuestionOut:
    """Atualiza uma pergunta existente."""
    try:
        q = svc.update_question(question_id, payload)
        return AnamnesisQuestionOut.model_validate(q)
    except AnamnesisQuestionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(question_id: UUID, svc: AnamnesisSvc) -> None:
    """Remove uma pergunta do template."""
    try:
        svc.delete_question(question_id)
    except AnamnesisQuestionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post("/questions/reorder", response_model=list[AnamnesisQuestionOut])
def reorder_questions(
    payload: AnamnesisReorderQuestionsInput, svc: AnamnesisSvc
) -> list[AnamnesisQuestionOut]:
    """Reordena as perguntas do formulário."""
    template = svc.get_or_create_default_template()
    try:
        questions = svc.reorder_questions(template.id, payload)
        return [AnamnesisQuestionOut.model_validate(q) for q in questions]
    except AnamnesisNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/submissions", response_model=AnamnesisSubmissionListOut)
def list_submissions(
    svc: AnamnesisSvc,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    include_pending: bool = Query(default=False),
    only_unlinked: bool = Query(default=False),
) -> AnamnesisSubmissionListOut:
    """Lista paginada das fichas preenchidas, mais recentes primeiro.

    `include_pending` traz também os links nunca respondidos; `only_unlinked`, só as fichas
    sem cliente nem reserva (para a profissional vincular).
    """
    subs = svc.list_submissions(
        limit=page_size,
        offset=(page - 1) * page_size,
        include_pending=include_pending,
        only_unlinked=only_unlinked,
    )
    return AnamnesisSubmissionListOut(
        items=[AnamnesisSubmissionOut.model_validate(s) for s in subs],
        total_count=svc.count_submissions(
            include_pending=include_pending, only_unlinked=only_unlinked
        ),
        page=page,
        page_size=page_size,
    )


@router.put("/submissions/{submission_id}/patient", response_model=AnamnesisSubmissionOut)
def link_submission_patient(
    submission_id: UUID, payload: SubmissionPatientLinkIn, svc: AnamnesisSvc
) -> AnamnesisSubmissionOut:
    """Vincula a ficha a uma cliente (ou desvincula com `patient_id: null`)."""
    try:
        sub = svc.link_patient(submission_id, payload.patient_id)
    except SubmissionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ficha de anamnese não encontrada") from exc
    except PatientNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente não encontrada") from exc
    return AnamnesisSubmissionOut.model_validate(sub)


@router.get(
    "/patient/{patient_id}", response_model=list[AnamnesisSubmissionOut]
)
def get_patient_submissions(
    patient_id: UUID, svc: AnamnesisSvc
) -> list[AnamnesisSubmissionOut]:
    """Retorna histórico de anamnese de um paciente específico."""
    subs = svc.get_patient_submissions(patient_id)
    return [AnamnesisSubmissionOut.model_validate(s) for s in subs]


@router.post("/submissions/token", response_model=AnamnesisSubmissionOut)
def generate_submission_token(
    svc: AnamnesisSvc,
    booking_id: UUID | None = None,
    patient_id: UUID | None = None,
    patient_name: str = "Paciente",
    patient_phone: str | None = None,
) -> AnamnesisSubmissionOut:
    """Gera um link/token de preenchimento para um paciente ou agendamento."""
    template = svc.get_or_create_default_template()
    sub = svc.create_or_get_submission(
        template_id=template.id,
        patient_id=patient_id,
        booking_id=booking_id,
        patient_name=patient_name,
        patient_phone=patient_phone,
    )
    return AnamnesisSubmissionOut.model_validate(sub)
