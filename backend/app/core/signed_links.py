"""Links públicos assinados (HMAC) para a paciente agir sem login (PV-01).

Por que assinatura e não token salvo no banco: `sessions` tem RLS sem bypass
(só lê com `app.professional_id`). Uma rota pública não sabe o tenant antes de
ler a linha. O token assinado carrega o tenant e o id; o servidor confere a
assinatura e só então abre a sessão de banco daquele tenant. Nada de afrouxar
o isolamento, e um token adulterado nunca chega ao banco.

Formato: base64url(kind[1] + professional_id[16] + entity_id[16]) + "." + base64url(hmac[:16]).
Os ids vão em bytes, não em texto: o link no WhatsApp fica com ~66 caracteres.
"""

import base64
import hashlib
import hmac
from dataclasses import dataclass
from uuid import UUID

from app.core.config import settings

_KINDS = frozenset({"S", "B"})  # S = sessão paga, B = agendamento provisório
_SIG_BYTES = 16


@dataclass(frozen=True)
class LinkTarget:
    kind: str
    professional_id: UUID
    entity_id: UUID


def _secret() -> bytes | None:
    secret = settings.LINK_SIGNING_SECRET
    if not secret and settings.ENV == "development":
        secret = settings.DEV_AUTH_SECRET  # conveniência local; produção exige a variável
    return secret.encode() if secret else None


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def is_enabled() -> bool:
    return _secret() is not None


def sign(kind: str, professional_id: UUID, entity_id: UUID) -> str | None:
    """Token para o link; None quando não há segredo configurado (falha fechada)."""
    if kind not in _KINDS:
        raise ValueError(f"tipo de link inválido: {kind}")
    secret = _secret()
    if secret is None:
        return None
    payload = kind.encode() + professional_id.bytes + entity_id.bytes
    sig = hmac.new(secret, payload, hashlib.sha256).digest()[:_SIG_BYTES]
    return f"{_b64(payload)}.{_b64(sig)}"


def verify(token: str) -> LinkTarget | None:
    """Devolve o alvo se a assinatura confere; None para qualquer token inválido."""
    secret = _secret()
    if secret is None or not token or token.count(".") != 1:
        return None
    payload_b64, sig_b64 = token.split(".")
    try:
        payload = _unb64(payload_b64)
        sig = _unb64(sig_b64)
    except (ValueError, TypeError):
        return None
    expected = hmac.new(secret, payload, hashlib.sha256).digest()[:_SIG_BYTES]
    if not hmac.compare_digest(sig, expected):
        return None
    if len(payload) != 33:
        return None
    kind = chr(payload[0])
    if kind not in _KINDS:
        return None
    return LinkTarget(kind, UUID(bytes=payload[1:17]), UUID(bytes=payload[17:33]))
