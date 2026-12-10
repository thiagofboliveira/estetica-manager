"""Rotas de Billing, Planos, Assinaturas e Webhooks do Asaas."""

import hmac
import logging
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool

from app.api.deps import (
    BillingManager,
    BillingSvc,
    CouponValidateRateLimit,
    CurrentUser,
    DbSession,
    can_manage_billing,
)
from app.core.config import settings
from app.schemas.billing import (
    CheckoutIn,
    CheckoutOut,
    CouponValidateIn,
    CouponValidateOut,
    PlanOut,
    SubscriptionStatusOut,
)
from app.services.billing_service import CheckoutConflictError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/plans", response_model=list[PlanOut])
def list_plans() -> list[PlanOut]:
    """Lista todos os planos e ciclos de precificação vigentes com regras de inauguração."""
    from app.services.billing_service import BillingService

    return BillingService.get_plans()


@router.get("/status", response_model=SubscriptionStatusOut)
def get_subscription_status(
    current_user: CurrentUser,
    session: DbSession,
    svc: BillingSvc,
) -> SubscriptionStatusOut:
    """Consulta o status da assinatura e dias restantes de trial da clínica logada."""
    if not current_user.clinic_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário não vinculado a uma clínica",
        )
    out = svc.get_status(current_user.clinic_id)
    return out.model_copy(
        update={"can_manage": can_manage_billing(current_user, session)}
    )


@router.post("/coupons/validate", response_model=CouponValidateOut)
def validate_coupon(
    payload: CouponValidateIn,
    svc: BillingSvc,
    _rate_limit: CouponValidateRateLimit,
) -> CouponValidateOut:
    """Valida um código de cupom de desconto para o ciclo escolhido."""
    return svc.validate_coupon(payload.code, payload.cycle)


@router.post("/checkout", response_model=CheckoutOut)
def checkout(
    payload: CheckoutIn,
    current_user: BillingManager,
    svc: BillingSvc,
) -> CheckoutOut:
    """Gera intenção de assinatura via Asaas (Pix/Cartão/Boleto) preservando o trial."""
    if not current_user.clinic_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário não vinculado a uma clínica",
        )

    try:
        return svc.checkout(
            clinic_id=current_user.clinic_id,
            user_email=current_user.email,
            user_name=current_user.name,
            payload=payload,
        )
    except (CheckoutConflictError, ValueError) as err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(err)
        ) from err
    except Exception as err:
        # Detalhe técnico fica só no log: devolver str(err) ao cliente vaza
        # resposta crua do gateway e mensagens internas.
        logger.exception("Erro ao processar checkout")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possível iniciar o checkout. Tente novamente em instantes.",
        ) from err


@router.post("/cancel", response_model=SubscriptionStatusOut)
def cancel_subscription(
    current_user: BillingManager,
    svc: BillingSvc,
) -> SubscriptionStatusOut:
    """Cancela a recorrência. O acesso segue até o fim do período já pago."""
    if not current_user.clinic_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário não vinculado a uma clínica",
        )
    try:
        # Quem chegou aqui passou por BillingManager.
        return svc.cancel(current_user.clinic_id).model_copy(update={"can_manage": True})
    except ValueError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err)) from err
    except Exception as err:
        logger.exception("Erro ao cancelar assinatura")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possível cancelar agora. Tente novamente em instantes.",
        ) from err


@router.post("/webhooks/asaas")
async def asaas_webhook(
    request: Request,
    asaas_access_token: Annotated[str | None, Header(alias="asaas-access-token")] = None,
) -> dict[str, str]:
    """Webhook do Asaas para recebimento e liquidação automática de assinaturas."""
    secret = settings.ASAAS_WEBHOOK_SECRET
    if not secret:
        # Fail-closed: sem segredo configurado qualquer um poderia forjar
        # "pagamento confirmado" e ativar assinatura de graça.
        logger.error("ASAAS_WEBHOOK_SECRET não configurado — webhook recusado")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook não configurado",
        )
    if not asaas_access_token or not hmac.compare_digest(
        asaas_access_token.encode(), secret.encode()
    ):
        logger.warning("Tentativa de webhook com token inválido ou ausente")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de webhook inválido",
        )

    try:
        body = await request.json()
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Corpo inválido"
        ) from err
    if not isinstance(body, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Corpo inválido"
        )
    event = body.get("event")
    # Eventos PAYMENT_* trazem "payment"; SUBSCRIPTION_* trazem "subscription"
    # (um objeto, cujo próprio "id" é o id da assinatura).
    payment = body.get("payment") or {}
    if not payment and isinstance(body.get("subscription"), dict):
        sub_obj = body["subscription"]
        payment = {"subscription": sub_obj.get("id"), "customer": sub_obj.get("customer")}

    if not event:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Evento ausente")

    # Banco síncrono FORA do event loop. O webhook trava a linha da assinatura
    # (FOR UPDATE) e o Asaas o dispara enquanto o checkout ainda segura essa
    # trava; rodando no loop, a espera congelava o loop, o checkout não
    # conseguia concluir e as duas requisições ficavam presas para sempre.
    await run_in_threadpool(_process_asaas_webhook, event, payment)
    return {"status": "received"}


def _process_asaas_webhook(event: str, payment: dict) -> None:
    from app.db.session import unsafe_session_without_tenant
    from app.repositories.clinic import ClinicRepository
    from app.repositories.coupon_repository import CouponRepository
    from app.repositories.subscription_repository import SubscriptionRepository
    from app.services.billing_service import BillingService

    with unsafe_session_without_tenant("asaas webhook processing") as db:
        svc = BillingService(
            subscription_repo=SubscriptionRepository(db),
            coupon_repo=CouponRepository(db),
            clinic_repo=ClinicRepository(db),
        )
        svc.handle_asaas_webhook(event, payment)
