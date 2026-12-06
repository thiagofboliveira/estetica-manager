from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import EventSvc, SaleSvc
from app.domain.events import EventName
from app.models.sale_item import SaleItem
from app.models.session import Session as SessionModel
from app.schemas.sale import (
    SaleCreate,
    SaleItemOut,
    SaleOut,
    SaleSimulationInput,
    SaleSimulationOut,
    SessionOut,
)
from app.services.sale_service import (
    IdempotencyKeyConflictError,
    PatientNotFoundForSaleError,
    ProcedureNotFoundForSaleError,
    SaleNotFoundError,
)

router = APIRouter(prefix="/sales", tags=["sales"])


def _to_sale_out(svc: SaleSvc, sale) -> SaleOut:
    items: list[SaleItem] = svc.get_items(sale.id)
    sessions: list[SessionModel] = svc.get_sessions_for_items([i.id for i in items])
    out = SaleOut.model_validate(sale)
    out.items = [SaleItemOut.model_validate(i) for i in items]
    out.sessions = [SessionOut.model_validate(s) for s in sessions]
    return out


@router.post("", response_model=SaleOut)
def create_sale(
    payload: SaleCreate,
    svc: SaleSvc,
    response: Response,
    events: EventSvc,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> SaleOut:
    """T-015/T-015a — contrato C-1 de idempotência: mesma Idempotency-Key
    + mesmo corpo em 24h devolve a MESMA venda com 200 (não cria
    duplicata). Chave nova ou corpo diferente com chave repetida segue
    o caminho normal: 201 para venda genuinamente nova, 409 se a MESMA
    chave for reusada com um corpo DIFERENTE (a intenção mudou)."""
    existing = (
        svc.find_existing_by_idempotency_key(idempotency_key)
        if idempotency_key
        else None
    )
    try:
        sale = svc.create(payload, idempotency_key)
    except PatientNotFoundForSaleError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Paciente não encontrado"
        ) from exc
    except ProcedureNotFoundForSaleError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Procedimento não encontrado"
        ) from exc
    except IdempotencyKeyConflictError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Idempotency-Key já usada com um corpo diferente",
        ) from exc
    except IntegrityError as exc:
        # Duplo clique simultâneo com a mesma chave: o índice único barrou a 2ª.
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Requisição duplicada em andamento. Aguarde e consulte a venda.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            str(exc),
        ) from exc
    # 200 só se devolveu a venda antiga (dentro do TTL); chave expirada gera venda nova.
    was_existing = existing is not None and sale.id == existing.id
    response.status_code = (
        status.HTTP_200_OK if was_existing else status.HTTP_201_CREATED
    )
    if not was_existing:
        # Só na criação genuína — idempotência devolvendo a mesma venda
        # (200) não é uma "primeira venda" nova acontecendo de novo.
        events.track_first(EventName.FIRST_SALE_RECORDED)
        if getattr(sale, "_reactivations_converted", 0) > 0:
            events.track_first(EventName.FIRST_REACTIVATION_CONVERTED)
    return _to_sale_out(svc, sale)


@router.post("/simulate", response_model=SaleSimulationOut)
def simulate_sale_pricing(payload: SaleSimulationInput, svc: SaleSvc) -> SaleSimulationOut:
    """A-10 / A-11: Simula precificação de procedimento sem persistir nada.
    Reusa calculate_sale() com taxas e split do tenant e alerta se a margem for negativa."""
    try:
        return svc.simulate(payload)
    except ProcedureNotFoundForSaleError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"Procedimento não encontrado: {exc.procedure_id}"
        ) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.get("/{sale_id}", response_model=SaleOut)

def get_sale(sale_id: UUID, svc: SaleSvc) -> SaleOut:
    try:
        sale = svc.get(sale_id)
    except SaleNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venda não encontrada") from exc
    return _to_sale_out(svc, sale)


@router.post("/{sale_id}/cancel", response_model=SaleOut)
def cancel_sale(
    sale_id: UUID,
    svc: SaleSvc,
    reason: str | None = None,
) -> SaleOut:
    """Cancela uma venda e todas as suas sessões não concluídas (TASK-017)."""
    try:
        sale = svc.cancel(sale_id, reason)
        return _to_sale_out(svc, sale)
    except SaleNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venda não encontrada") from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.post("/{sale_id}/refund", response_model=SaleOut)
def refund_sale(
    sale_id: UUID,
    svc: SaleSvc,
    reason: str | None = None,
) -> SaleOut:
    """Estorna uma venda e cancela as sessões pendentes/agendadas (TASK-017)."""
    try:
        sale = svc.refund(sale_id, reason)
        return _to_sale_out(svc, sale)
    except SaleNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venda não encontrada") from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
