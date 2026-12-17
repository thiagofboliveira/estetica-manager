from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Plan(Base, TimestampMixin):
    """Plano do SaaS para fins de funcionalidades.

    `subscriptions.plan_id` aponta para cá. O preço continua em
    `app/domain/billing/pricing.py`; aqui fica só o que cada plano libera.
    Não é tabela de tenant: é configuração da plataforma, escrita só pelo
    Super Admin (sessão com `app.bypass_tenant`).
    """

    __tablename__ = "plans"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Plano que uma clínica nova recebe ao ganhar a assinatura de teste.
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )


class PlanFeature(Base, TimestampMixin):
    """Uma funcionalidade ligada ou desligada num plano.

    Sem linha para a funcionalidade = ligada (ver `resolve_features`).
    """

    __tablename__ = "plan_features"

    plan_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("plans.id", ondelete="CASCADE"),
        primary_key=True,
    )
    feature_key: Mapped[str] = mapped_column(String(50), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
