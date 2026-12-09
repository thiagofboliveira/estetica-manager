"""Inscrição em Web Push (aviso de agendamento novo com o app fechado)."""

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import Field

from app.api.deps import CurrentProfessional, DbSession
from app.core.config import get_settings
from app.repositories.push_subscription import PushSubscriptionRepository
from app.schemas.base import InputSchema, OutputSchema
from app.services.push_service import PushService, push_enabled

router = APIRouter(prefix="/push", tags=["push"])


class PushKeys(InputSchema):
    p256dh: str = Field(min_length=1, max_length=255)
    auth: str = Field(min_length=1, max_length=255)


class PushSubscribeIn(InputSchema):
    endpoint: str = Field(min_length=1, max_length=2048)
    keys: PushKeys


class PushUnsubscribeIn(InputSchema):
    endpoint: str = Field(min_length=1, max_length=2048)


class PushPublicKeyOut(OutputSchema):
    public_key: str


def _service(session: DbSession, professional_id: CurrentProfessional) -> PushService:
    return PushService(PushSubscriptionRepository(session, professional_id))


@router.get("/public-key", response_model=PushPublicKeyOut)
def get_public_key(_session: DbSession) -> PushPublicKeyOut:
    """Chave pública VAPID — o navegador precisa dela para se inscrever."""
    if not push_enabled():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Notificações push não configuradas"
        )
    return PushPublicKeyOut(public_key=get_settings().VAPID_PUBLIC_KEY or "")


@router.post("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
def subscribe(
    body: PushSubscribeIn,
    session: DbSession,
    professional_id: CurrentProfessional,
    user_agent: str | None = Header(default=None),
) -> None:
    _service(session, professional_id).subscribe(
        body.endpoint,
        body.keys.p256dh,
        body.keys.auth,
        user_agent[:255] if user_agent else None,
    )


@router.post("/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(
    body: PushUnsubscribeIn, session: DbSession, professional_id: CurrentProfessional
) -> None:
    _service(session, professional_id).unsubscribe(body.endpoint)
