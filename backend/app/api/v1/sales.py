from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import EventSvc, SaleSvc
from app.core.money import format_brl
from app.domain.events import EventName
from app.domain.messaging.templates import build_charge_message, build_receipt_message
from app.domain.payments.pix import build_pix_payload
from app.models.sale import SaleStatus
from app.models.sale_item import SaleItem
from app.models.session import Session as SessionModel
from app.schemas.payments import ReceiptOut
from app.schemas.sale import (
    SaleCreate,
    SaleItemOut,
    SaleOut,
    SaleSimulationInput,
    SaleSimulationOut,
    SessionOut,
)
from app.services.sale_legs import payment_legs
from app.services.sale_service import (
    BookingNotConvertibleError,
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
    except BookingNotConvertibleError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Este agendamento já foi convertido em venda, cancelado ou marcado como falta.",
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


def _leg_label(leg) -> str:
    label = _PAYMENT_LABEL.get(leg.payment_method, leg.payment_method)
    return f"{label} em {leg.installments}x" if leg.payment_method == "CREDIT" and leg.installments > 1 else label


_PAYMENT_LABEL = {
    "PIX": "Pix",
    "DEBIT": "Cartão de débito",
    "CREDIT": "Cartão de crédito",
    "CASH": "Dinheiro",
    "TRANSFER": "Transferência",
}


@router.get("/{sale_id}/receipt", response_model=ReceiptOut)
def get_receipt(sale_id: UUID, svc: SaleSvc) -> ReceiptOut:
    """Recibo e (se Pix) a cobrança com "copia e cola", prontos para o WhatsApp.

    O valor é o `gross_amount` da venda, já com desconto: o que a cliente paga.
    """
    try:
        sale = svc.get(sale_id)
    except SaleNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venda não encontrada") from exc

    if sale.status != SaleStatus.ACTIVE:
        # Venda cancelada/estornada: nem recibo nem cobrança Pix com o valor dela.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta venda foi cancelada ou estornada: não há recibo nem cobrança."
        )

    patient = svc._patients.get(sale.patient_id)
    prof = svc._professionals.get_by_id(svc._sales._professional_id)
    names = []
    for item in svc.get_items(sale.id):
        proc = svc._procedures.get(item.procedure_id)
        label = proc.name if proc else "Procedimento"
        names.append(label if item.quantity == 1 else f"{item.quantity}x {label}")

    patient_name = patient.name if patient else "Paciente"
    method = sale.payment_method.value
    amount_brl = format_brl(sale.gross_amount)
    legs = payment_legs(sale)
    if len(legs) > 1:
        # RV-02: venda dividida. O recibo lista cada forma com o seu valor.
        payment_label = " + ".join(f"{_leg_label(leg)} {format_brl(leg.amount)}" for leg in legs)
    else:
        payment_label = _PAYMENT_LABEL.get(method, method)
    receipt = build_receipt_message(patient_name, names, amount_brl, payment_label)

    # A cobrança Pix é só da parte paga no Pix (a venda toda, se for toda no Pix).
    pix_leg = next((leg for leg in legs if leg.payment_method == "PIX"), None)
    pix_key = prof.pix_key if prof else None
    pix_payload = charge = None
    if pix_leg is not None and pix_key and pix_leg.amount > 0:
        pix_payload = build_pix_payload(
            key=pix_key,
            merchant_name=prof.name if prof else "",
            amount=pix_leg.amount,
            txid=f"V{sale.id.hex[:20]}",
        )
        charge = build_charge_message(patient_name, names, format_brl(pix_leg.amount), pix_payload)

    return ReceiptOut(
        amount=sale.gross_amount,
        payment_method=method,
        receipt_message=receipt,
        charge_message=charge,
        pix_payload=pix_payload,
        pix_amount=pix_leg.amount if pix_leg is not None else None,
        pix_configured=bool(pix_key),
        patient_name=patient_name,
        patient_phone=patient.phone if patient else None,
        consent_whatsapp=bool(patient and patient.consent_whatsapp),
    )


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
