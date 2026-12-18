"""Web Push: guarda inscrições e avisa a profissional de agendamento novo.

O envio é "melhor esforço": falha de push nunca derruba nem desfaz o
agendamento da paciente. Inscrição que o serviço de push informa como
inexistente (404/410) é apagada para não acumular lixo.
"""

import json
import logging
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from pywebpush import WebPushException, webpush

from app.core.config import get_settings
from app.db.session import tenant_session
from app.models.push_subscription import PushSubscription
from app.repositories.professional import ProfessionalRepository
from app.repositories.push_subscription import PushSubscriptionRepository

logger = logging.getLogger(__name__)

_GONE = (404, 410)


def push_enabled() -> bool:
    s = get_settings()
    return bool(s.VAPID_PUBLIC_KEY and s.VAPID_PRIVATE_KEY and s.VAPID_SUBJECT)


class PushService:
    def __init__(self, repo: PushSubscriptionRepository) -> None:
        self._repo = repo

    def subscribe(
        self, endpoint: str, p256dh: str, auth: str, user_agent: str | None
    ) -> PushSubscription:
        """Idempotente: reinscrever o mesmo aparelho só atualiza as chaves."""
        existing = self._repo.get_by_endpoint(endpoint)
        if existing:
            existing.p256dh = p256dh
            existing.auth = auth
            existing.user_agent = user_agent
            return existing
        sub = PushSubscription(
            endpoint=endpoint, p256dh=p256dh, auth=auth, user_agent=user_agent
        )
        return self._repo.add(sub)

    def unsubscribe(self, endpoint: str) -> None:
        existing = self._repo.get_by_endpoint(endpoint)
        if existing:
            self._repo._session.delete(existing)


def _send(sub: PushSubscription, payload: str) -> bool:
    """True se a inscrição ainda vale; False se o serviço disse que sumiu."""
    s = get_settings()
    try:
        webpush(
            subscription_info={
                "endpoint": sub.endpoint,
                "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
            },
            data=payload,
            vapid_private_key=s.VAPID_PRIVATE_KEY,
            vapid_claims={"sub": s.VAPID_SUBJECT},
            ttl=60 * 60 * 12,
            timeout=10,
        )
        return True
    except WebPushException as exc:
        if exc.status_code in _GONE:
            return False
        logger.warning("web push falhou (%s): %s", exc.status_code, exc)
        return True
    except Exception:
        logger.exception("web push: erro inesperado")
        return True


def notify_new_booking(
    professional_id: UUID,
    patient_name: str,
    procedure_name: str | None,
    scheduled_at: datetime,
) -> None:
    """Chamada em background após criar agendamento público. Nunca levanta."""
    if not push_enabled():
        return
    try:
        with tenant_session(professional_id) as session:
            prof = ProfessionalRepository(session, professional_id).get_by_id(professional_id)
            tz = ZoneInfo(prof.timezone if prof and prof.timezone else "America/Sao_Paulo")
            when = scheduled_at.astimezone(tz).strftime("%d/%m às %H:%M")
            payload = json.dumps(
                {
                    "title": "Novo agendamento",
                    "body": f"{patient_name} — {procedure_name or 'Procedimento'} em {when}",
                    "url": "/dashboard",
                }
            )
            repo = PushSubscriptionRepository(session, professional_id)
            for sub in repo.list_all():
                if not _send(sub, payload):
                    session.delete(sub)
    except Exception:
        logger.exception("web push: falha ao notificar agendamento novo")


def notify_new_question(professional_id: UUID, text: str) -> None:
    """Dúvida nova no chat da página pública (AST-G5). Em background; nunca levanta.

    O texto já chega mascarado (sem telefone, CPF ou e-mail).
    """
    if not push_enabled():
        return
    try:
        with tenant_session(professional_id) as session:
            preview = text if len(text) <= 90 else text[:87] + "..."
            payload = json.dumps(
                {
                    "title": "Dúvida nova no seu link",
                    "body": preview,
                    "url": "/assistente",
                }
            )
            repo = PushSubscriptionRepository(session, professional_id)
            for sub in repo.list_all():
                if not _send(sub, payload):
                    session.delete(sub)
    except Exception:
        logger.exception("web push: falha ao notificar dúvida nova")
