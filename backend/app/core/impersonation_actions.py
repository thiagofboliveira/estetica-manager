"""RS-02: registra as requisições que MUDAM dado feitas sob "Entrar como".

A dependência `get_current_professional_id` (security.py) marca `request.state.impersonation`
só DEPOIS de provar que o ator é Super Admin. Este middleware lê a marca quando
a resposta já existe (precisa do status) e grava uma linha em
`impersonation_actions`: método, caminho SEM query string e SEM corpo, status.
Nada de dado pessoal. Falha ao gravar nunca derruba a resposta já produzida.
"""

import logging

from fastapi import Request

from app.db.session import unsafe_session_without_tenant
from app.repositories.saas_metrics_repository import PlatformMetricsRepository

logger = logging.getLogger(__name__)

MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


async def audit_impersonated_writes(request: Request, call_next):
    response = await call_next(request)
    marker = getattr(request.state, "impersonation", None)
    if marker is not None and request.method in MUTATING_METHODS:
        actor_id, target_id = marker
        try:
            with unsafe_session_without_tenant("auditar ação sob impersonação") as session:
                PlatformMetricsRepository(session).add_impersonation_action(
                    actor_id=actor_id,
                    target_id=target_id,
                    method=request.method,
                    path=request.url.path[:500],
                    status_code=response.status_code,
                )
        except Exception:
            logger.exception("falha ao auditar ação sob impersonação")
    return response
