"""B-02: cadastro público (self-serve) com 30 dias de teste sem pagamento."""

import logging

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import SignupRateLimit, SignupSvc
from app.schemas.signup import SignupInput, SignupOutput
from app.services.signup_service import SignupError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/public", tags=["signup"])


@router.post(
    "/signup", response_model=SignupOutput, status_code=status.HTTP_202_ACCEPTED
)
def public_signup(
    body: SignupInput,
    request: Request,
    service: SignupSvc,
    _rate_limit: SignupRateLimit,
) -> SignupOutput:
    """Cria a clínica e manda o convite por e-mail. A pessoa define a
    senha pelo link e entra já no teste grátis.

    202 com a mesma resposta para e-mail novo e e-mail que já tem conta:
    a rota não revela quem é cliente. 400 para WhatsApp inválido, 502 se
    o Supabase Auth estiver fora.
    """
    try:
        result = service.signup(
            name=body.name,
            clinic_name=body.clinic_name,
            email=str(body.email),
            phone=body.phone,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            attribution=body.attribution.model_dump(exclude_none=True)
            if body.attribution
            else None,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    except SignupError as exc:
        logger.error("signup: falha no Supabase Auth: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Não conseguimos criar sua conta agora. Tente de novo em alguns minutos.",
        ) from exc

    if result.created:
        logger.info("signup: nova clínica cadastrada (user %s)", result.user_id)
    return SignupOutput(email=result.email)
