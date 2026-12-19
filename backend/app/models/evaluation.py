"""Ficha de avaliação preenchida pela profissional na consulta (EV-01).

Separada da anamnese de propósito: aquela é da paciente (link público, TCLE,
alerta de risco); esta é da profissional, dentro do app, uma por data.

Dado de saúde (LGPD): isolamento por professional_id (TenantModel + RLS) e
nunca entra no contexto do assistente de IA.
"""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantModel

__all__ = ["EvaluationFieldType", "EvaluationQuestion", "Evaluation"]


class EvaluationFieldType(StrEnum):
    TEXT = "text"
    LONG_TEXT = "long_text"
    SELECT = "select"  # escolhe uma opção (ex.: fototipo)
    MULTI_SELECT = "multi_select"  # marca várias (ex.: manchas)
    YES_NO = "yes_no"


class EvaluationQuestion(TenantModel):
    __tablename__ = "evaluation_questions"

    section: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    field_type: Mapped[str] = mapped_column(String(30), nullable=False)
    options: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Evaluation(TenantModel):
    __tablename__ = "evaluations"

    patient_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    evaluated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )
    # Lista de {question_id, section, title, field_type, value}. O enunciado é
    # copiado no momento do preenchimento: editar a ficha não reescreve o histórico.
    answers: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
