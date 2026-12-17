"""User — espelho de auth.users do Supabase.

Sem password_hash: a fonte de verdade de identidade é o Supabase Auth.
O backend valida JWT (app/core/security.py), nunca emite nem armazena
senha. Ver MVP v6 §7 e ../../ENGENHARIA.md invariante I2.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin

# Papel da conta da plataforma. `is_superuser` sozinho não basta: o seed de dev
# usa uma admin de clínica com is_superuser=True para testar telas de super admin.
PLATFORM_ROLE = "superadmin"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    # Mesmo id do auth.users do Supabase — não gerado aqui.
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    clinic_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(nullable=False)
    email: Mapped[str] = mapped_column(nullable=False, unique=True)
    role: Mapped[str] = mapped_column(default="user", nullable=False)
    is_superuser: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    terms_accepted_at: Mapped[datetime | None] = mapped_column(nullable=True)
    terms_version: Mapped[str | None] = mapped_column(nullable=True)

    @property
    def is_platform_account(self) -> bool:
        """Conta da plataforma (Super Admin do Lumina): opera o SaaS, não atende.

        Nunca faz parte de clínica, não entra na equipe, no "Toda a clínica" nem
        tem agenda pública. Ver PLATFORM_ROLE.
        """
        return self.role == PLATFORM_ROLE
