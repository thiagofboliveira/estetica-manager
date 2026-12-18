"""Assistente da página pública (BACKLOG_ASSISTENTE_HIBRIDO.md, fase 1).

- AssistantFaq: dúvida frequente que a profissional cadastra; o chat mostra
  como botão e, na fase 2, a IA consulta por ferramenta.
- AssistantQuestion: dúvida digitada no campo livre do chat. Já chega
  mascarada (telefone, CPF, e-mail): ver domain/assistant/privacy.py.

Tenant por professional_id (RLS). clinic_id fica ao lado para o futuro link
por clínica (DEC-06), como em CampaignTemplate.
"""

from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantModel

__all__ = ["AssistantFaq", "AssistantQuestion"]


class AssistantFaq(TenantModel):
    __tablename__ = "assistant_faqs"

    clinic_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # NULL = dúvida geral da clínica ("aceita cartão?", "tem estacionamento?").
    procedure_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("procedures.id", ondelete="SET NULL"),
        nullable=True,
    )
    question: Mapped[str] = mapped_column(String(200), nullable=False)
    answer: Mapped[str] = mapped_column(String(1000), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AssistantQuestion(TenantModel):
    __tablename__ = "assistant_questions"

    clinic_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    text: Mapped[str] = mapped_column(String(500), nullable=False)
    # De onde a paciente veio: "whatsapp", "instagram"... (lista fixa no schema).
    origin: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Resposta da IA (DEC-08). status: answered | not_found | sensitive |
    # rejected | error | cap_reached | off. Só "answered" chegou à paciente.
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    answer: Mapped[str | None] = mapped_column(String(600), nullable=True)
    answer_category: Mapped[str | None] = mapped_column(String(30), nullable=True)
    answer_procedure_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("procedures.id", ondelete="SET NULL"),
        nullable=True,
    )
    # Por que a validação descartou a resposta (ex.: numero_inventado).
    reject_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    tokens_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_out: Mapped[int | None] = mapped_column(Integer, nullable=True)
