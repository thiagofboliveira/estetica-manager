"""Funcionalidades que o Super Admin liga e desliga por plano.

Puro: sem SQLAlchemy, sem FastAPI, sem I/O.

O catálogo vive no código porque cada chave precisa de código que a respeite
(rota bloqueada, item do menu escondido). O que está ligado em cada plano vive
no banco (`plan_features`) e muda pela tela de Planos do Super Admin, sem deploy.

Regra de segurança: o que o banco não diz conta como LIGADO. Uma funcionalidade
nova no catálogo, ou um plano sem linha para ela, nunca some da tela de quem já
usa; só some quando alguém desliga de propósito.
"""

from collections.abc import Mapping
from dataclasses import dataclass

STOCK = "stock"
VIP_CLUB = "vip_club"


@dataclass(frozen=True)
class FeatureDefinition:
    key: str
    name: str
    description: str


FEATURES: tuple[FeatureDefinition, ...] = (
    FeatureDefinition(
        key=STOCK,
        name="Estoque e insumos",
        description="Cadastro de insumos, baixa no estoque pela venda e controle de frascos abertos.",
    ),
    FeatureDefinition(
        key=VIP_CLUB,
        name="Clube VIP e fidelidade",
        description="Pontos por compra, níveis VIP, recompensas, indicação e cartão VIP da cliente.",
    ),
)

FEATURE_KEYS: frozenset[str] = frozenset(f.key for f in FEATURES)


def is_known_feature(key: str) -> bool:
    return key in FEATURE_KEYS


def resolve_features(enabled_by_key: Mapping[str, bool] | None) -> dict[str, bool]:
    """Mapa completo do catálogo. Sem linha no banco (ou sem plano) = ligada."""
    stored = enabled_by_key or {}
    return {f.key: bool(stored.get(f.key, True)) for f in FEATURES}
