"""Inscrição de Web Push: um aparelho/navegador que aceitou receber avisos.

Uma profissional pode ter várias (celular + computador). O `endpoint` é único
no mundo, mas a unicidade é por profissional: duas contas no mesmo navegador
guardam cada uma a sua inscrição.
"""


from sqlalchemy import String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantModel


class PushSubscription(TenantModel):
    __tablename__ = "push_subscriptions"

    endpoint: Mapped[str] = mapped_column(Text, nullable=False)
    p256dh: Mapped[str] = mapped_column(String(255), nullable=False)
    auth: Mapped[str] = mapped_column(String(255), nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)

    __table_args__ = (
        UniqueConstraint("professional_id", "endpoint", name="uq_push_subscriptions_endpoint"),
    )



__all__ = ["PushSubscription"]
