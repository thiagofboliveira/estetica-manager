"""Procedure. type distingue serviço (tem janela de retorno) de produto
revendido (não tem) — sem isso, revenda de dermocosmético seria forçada
a virar um "procedimento" falso, poluindo o ranking (MVP v6 §9).

price e estimated_cost aqui são DEFAULTS de UI, nunca fonte de verdade:
o valor aplicado numa venda é congelado no snapshot (invariante I3) e
mudar o procedimento depois não altera vendas passadas.
"""

from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Enum, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantModel


class ProcedureType(StrEnum):
    SERVICE = "SERVICE"
    PRODUCT = "PRODUCT"


class SessionPlan(StrEnum):
    """Rótulo informativo do catálogo — "este serviço normalmente é
    feito em uma ou várias sessões". Deliberadamente desacoplado do
    número real de sessões vendido (SaleItem/pacote): são conceitos
    diferentes, ver docs/pending/BACKLOG_FILTROS_E_LAYOUT.md (E2)."""

    SINGLE = "SINGLE"
    MULTIPLE = "MULTIPLE"


class Modality(StrEnum):
    """IN_PERSON | REMOTE (MVP v7.1 §9, T-009a).

    Copiada para sessions.modality NA CRIAÇÃO da sessão — nunca resolvida
    por COALESCE na leitura. Se fosse resolvida na leitura, mudar o
    default do procedimento reescreveria a modalidade de sessões
    passadas (mesmo princípio do snapshot financeiro, invariante I3,
    aplicado a um dado operacional).
    """

    IN_PERSON = "IN_PERSON"
    REMOTE = "REMOTE"


class Procedure(TenantModel):
    __tablename__ = "procedures"

    name: Mapped[str] = mapped_column(nullable=False)
    type: Mapped[ProcedureType] = mapped_column(
        Enum(ProcedureType, name="procedure_type", native_enum=False),
        default=ProcedureType.SERVICE,
        nullable=False,
    )
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2, asdecimal=True))
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2, asdecimal=True))
    # Nulo para PRODUCT — produto revendido não tem janela de retorno.
    return_interval_days: Mapped[int | None] = mapped_column(nullable=True)
    # Duração do atendimento. None = usa o horário padrão da agenda
    # (financial_settings.slot_duration_minutes): não inventamos valor para o que já existe.
    duration_minutes: Mapped[int | None] = mapped_column(nullable=True)
    default_modality: Mapped[Modality] = mapped_column(
        Enum(Modality, name="modality", native_enum=False),
        default=Modality.IN_PERSON,
        nullable=False,
    )
    # Override de comissão/split específico deste procedimento (E6 / P1)
    split_override: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2, asdecimal=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    is_invasive: Mapped[bool] = mapped_column(default=False, nullable=False)
    session_plan: Mapped[SessionPlan] = mapped_column(
        Enum(SessionPlan, name="procedure_session_plan", native_enum=False),
        default=SessionPlan.SINGLE,
        nullable=False,
    )
    # Link (https://...) ou foto enviada pela plataforma, comprimida no navegador (data URL).
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Conteúdo que o assistente da página pública mostra (0063, AST-C1).
    # NULL = não cadastrado; o chat diz que a profissional responde.
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    preparation: Mapped[str | None] = mapped_column(String(1500), nullable=True)
    aftercare: Mapped[str | None] = mapped_column(String(1500), nullable=True)

    supplies = relationship(
        "ProcedureSupply",
        back_populates="procedure",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

