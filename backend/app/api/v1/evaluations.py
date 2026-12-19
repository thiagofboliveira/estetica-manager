"""Ficha de avaliação preenchida pela profissional (EV-01).

Dado de saúde (LGPD): 404 — nunca 403 — para recurso de outro tenant.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import EvaluationSvc
from app.schemas.evaluation import (
    EvaluationCreate,
    EvaluationFormOut,
    EvaluationOut,
    EvaluationQuestionCreate,
    EvaluationQuestionOut,
    EvaluationQuestionUpdate,
    EvaluationReorderInput,
    EvaluationUpdate,
)
from app.services.evaluation_service import (
    EvaluationNotFoundError,
    EvaluationQuestionNotFoundError,
    InvalidAnswerError,
    PatientNotFoundError,
)

router = APIRouter(prefix="/evaluations", tags=["evaluations"])

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Não encontrado")


def _bad(exc: InvalidAnswerError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


@router.get("/form", response_model=EvaluationFormOut)
def get_form(svc: EvaluationSvc, include_inactive: bool = False) -> EvaluationFormOut:
    questions = svc.get_form(include_inactive=include_inactive)
    return EvaluationFormOut(
        questions=[EvaluationQuestionOut.model_validate(q) for q in questions]
    )


@router.post(
    "/questions",
    response_model=EvaluationQuestionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    payload: EvaluationQuestionCreate, svc: EvaluationSvc
) -> EvaluationQuestionOut:
    return EvaluationQuestionOut.model_validate(svc.create_question(payload))


@router.put("/questions/{question_id}", response_model=EvaluationQuestionOut)
def update_question(
    question_id: UUID, payload: EvaluationQuestionUpdate, svc: EvaluationSvc
) -> EvaluationQuestionOut:
    try:
        return EvaluationQuestionOut.model_validate(
            svc.update_question(question_id, payload)
        )
    except EvaluationQuestionNotFoundError:
        raise _NOT_FOUND from None
    except InvalidAnswerError as exc:
        raise _bad(exc) from None


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(question_id: UUID, svc: EvaluationSvc) -> Response:
    try:
        svc.delete_question(question_id)
    except EvaluationQuestionNotFoundError:
        raise _NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/questions/reorder", status_code=status.HTTP_204_NO_CONTENT)
def reorder_questions(payload: EvaluationReorderInput, svc: EvaluationSvc) -> Response:
    svc.reorder_questions(payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("", response_model=EvaluationOut, status_code=status.HTTP_201_CREATED)
def create_evaluation(payload: EvaluationCreate, svc: EvaluationSvc) -> EvaluationOut:
    try:
        return EvaluationOut.model_validate(svc.create_evaluation(payload))
    except PatientNotFoundError:
        raise _NOT_FOUND from None
    except InvalidAnswerError as exc:
        raise _bad(exc) from None


@router.get("/patient/{patient_id}", response_model=list[EvaluationOut])
def list_patient_evaluations(
    patient_id: UUID, svc: EvaluationSvc
) -> list[EvaluationOut]:
    try:
        items = svc.list_for_patient(patient_id)
    except PatientNotFoundError:
        raise _NOT_FOUND from None
    return [EvaluationOut.model_validate(e) for e in items]


@router.get("/{evaluation_id}", response_model=EvaluationOut)
def get_evaluation(evaluation_id: UUID, svc: EvaluationSvc) -> EvaluationOut:
    try:
        return EvaluationOut.model_validate(svc.get_evaluation(evaluation_id))
    except EvaluationNotFoundError:
        raise _NOT_FOUND from None


@router.put("/{evaluation_id}", response_model=EvaluationOut)
def update_evaluation(
    evaluation_id: UUID, payload: EvaluationUpdate, svc: EvaluationSvc
) -> EvaluationOut:
    try:
        return EvaluationOut.model_validate(
            svc.update_evaluation(evaluation_id, payload)
        )
    except EvaluationNotFoundError:
        raise _NOT_FOUND from None
    except InvalidAnswerError as exc:
        raise _bad(exc) from None


@router.delete("/{evaluation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evaluation(evaluation_id: UUID, svc: EvaluationSvc) -> Response:
    try:
        svc.delete_evaluation(evaluation_id)
    except EvaluationNotFoundError:
        raise _NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
