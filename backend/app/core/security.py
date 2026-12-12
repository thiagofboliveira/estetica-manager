"""Validação de JWT do Supabase. O backend VALIDA tokens, nunca emite.

professional_id vem SEMPRE do claim `sub` — nunca de path/query/header/
body (ver ../../ENGENHARIA.md, invariante I2). Esta é a única origem de
tenant na aplicação inteira.
"""

import logging
from contextlib import suppress
from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import settings

_bearer = HTTPBearer(auto_error=True)

logger = logging.getLogger(__name__)

IMPERSONATE_HEADER = "X-Impersonate-User"


@lru_cache(maxsize=1)
def _jwk_client() -> PyJWKClient:
    """Cache de chaves com refetch automático em rotação (kid desconhecido).

    lifespan=600 casa com o cache do edge do Supabase: mais longo rejeita
    token válido após rotação, mais curto vira 1 HTTP por chamada de API.
    """
    return PyJWKClient(
        f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json",
        cache_keys=True,
        lifespan=600,
        max_cached_keys=8,
    )


def _decode_dev(token: str) -> dict:
    """Modo dev local: token HS256 assinado com dev_secret, sem
    Supabase. SÓ é alcançado quando ENV=development — em produção esta função nunca é chamada (ver _decode).
    """
    # S-01b: sem fallback. Um segredo com default hardcoded é um segredo
    # público — e este assina tokens de superadmin. Falhar ruidosamente em
    # dev é barato; conceder acesso com segredo conhecido não é.
    if not settings.DEV_AUTH_SECRET:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="DEV_AUTH_SECRET não configurado — defina no .env para usar o modo dev",
        )
    try:
        return jwt.decode(
            token,
            settings.DEV_AUTH_SECRET,
            algorithms=["HS256"],
            audience=settings.SUPABASE_JWT_AUDIENCE,
            options={"require": ["exp", "sub", "aud"], "verify_exp": True},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _decode(token: str) -> dict:
    if settings.ENV == "development":
        return _decode_dev(token)

    try:
        signing_key = _jwk_client().get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            # Lista explícita — nunca aceite o alg do header do token nem
            # inclua "none" (bypass clássico de verificação).
            algorithms=["ES256", "RS256"],
            audience=settings.SUPABASE_JWT_AUDIENCE,
            issuer=f"{settings.SUPABASE_URL}/auth/v1",
            options={
                "require": ["exp", "sub", "aud", "iss"],
                "verify_exp": True,
                "verify_aud": True,
                "verify_iss": True,
                "verify_signature": True,
            },
        )
    except jwt.PyJWTError as exc:
        # Mensagem genérica de propósito: distinguir "expirado" de
        # "assinatura inválida" entrega informação a quem sonda a API.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _authorize_impersonation(actor_id: UUID, target_id: UUID) -> None:
    """Só um Super Admin ativo pode agir como outro usuário, e o alvo precisa existir.

    Falha com 404 para alvo inexistente e 403 para quem não é Super Admin.
    """
    from app.db.session import unsafe_session_without_tenant
    from app.repositories.user import UserRepository

    with unsafe_session_without_tenant("impersonation: validar ator e alvo") as db:
        repo = UserRepository(db)
        actor = repo.get_by_id(actor_id)
        if (
            actor is None
            or not actor.is_active
            or (actor.role != "superadmin" and not actor.is_superuser)
        ):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Apenas Super Admin pode ver como outro usuário"
            )
        if repo.get_by_id(target_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")


def get_current_professional_id(
    request: Request,
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
    x_impersonate_user: str | None = Header(default=None, alias=IMPERSONATE_HEADER),
) -> UUID:
    """ÚNICA origem de professional_id na aplicação inteira.

    O `sub` do Supabase é o auth.users.id. Assumimos mapeamento 1:1
    User <-> Professional.

    Exceção única e explícita (I2): o Super Admin pode enviar
    `X-Impersonate-User`. O ator continua vindo do JWT validado; o header só
    é honrado depois de provar no banco que o ator é Super Admin e que o alvo
    existe. Um header de não-Super Admin dá 403, nunca é ignorado em silêncio.
    """
    claims = _decode(creds.credentials)

    if claims.get("role") != settings.SUPABASE_JWT_AUDIENCE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Role não autorizada")

    try:
        actor_id = UUID(claims["sub"])
    except (KeyError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Claim sub inválido") from exc

    # Token de impersonação do modo dev: o ator real vem na claim.
    dev_actor = claims.get("impersonated_by")
    if dev_actor and not x_impersonate_user:
        with suppress(ValueError):
            request.state.impersonation = (UUID(str(dev_actor)), actor_id)
        return actor_id

    if not x_impersonate_user:
        return actor_id

    try:
        target_id = UUID(x_impersonate_user)
    except ValueError as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "X-Impersonate-User inválido"
        ) from exc

    # Ver como si mesmo (visão de gerente da própria clínica) é um no-op.
    if target_id == actor_id:
        return actor_id

    # Token já impersonado (dev) não encadeia outra impersonação.
    if claims.get("impersonated_by"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Impersonação não encadeia")

    _authorize_impersonation(actor_id, target_id)
    logger.info("impersonation actor=%s target=%s", actor_id, target_id)
    request.state.impersonation = (actor_id, target_id)
    return target_id
