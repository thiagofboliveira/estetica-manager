from uuid import UUID, uuid4

from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Clinic(Base, TimestampMixin):
    """Clínica — entidade de Tenant organizacional no SaaS Multi-Tenant.

    Representa a empresa/clínica contratante do SaaS, agrupando profissionais,
    usuários e configurações de atendimento.
    """

    __tablename__ = "clinics"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    name: Mapped[str] = mapped_column(nullable=False)
    document: Mapped[str | None] = mapped_column(nullable=True)  # CNPJ / CPF
    phone: Mapped[str | None] = mapped_column(nullable=True)
    email: Mapped[str | None] = mapped_column(nullable=True)
    plan: Mapped[str] = mapped_column(default="standard", nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    # Passe livre: concedido à mão pelo Super Admin (parceiras, cortesias). A clínica
    # usa o produto sem assinatura paga e sem o aviso de teste vencido.
    free_pass: Mapped[bool] = mapped_column(
        default=False, server_default="false", nullable=False
    )
    # Assistente da página pública com IA (DEC-08): ligado à mão no super-admin,
    # com teto de respostas por mês. Desligado = chat só com botões.
    assistant_ai_enabled: Mapped[bool] = mapped_column(
        default=False, server_default="false", nullable=False
    )
    assistant_ai_monthly_cap: Mapped[int] = mapped_column(
        default=300, server_default="300", nullable=False
    )
    # Origem do cadastro público (0065): utm_*, domínio de origem e página de
    # entrada, gravados uma vez no POST /public/signup. NULL = cadastro antigo
    # ou criado pelo super-admin.
    signup_attribution: Mapped[dict | None] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=True
    )
