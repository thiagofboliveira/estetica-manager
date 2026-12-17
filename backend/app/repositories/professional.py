"""ProfessionalRepository — não usa TenantRepository porque Professional
É o tenant (tem `id`, não `professional_id`) — não filtra por si mesma.

RLS não se aplica aqui do mesmo jeito: a policy de `professionals` (ver
migration 0001) usa `id = current_setting(...)`, não `professional_id`.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.professional import Professional
from app.models.user import PLATFORM_ROLE, User


class ProfessionalRepository:
    def __init__(self, session: Session, professional_id: UUID) -> None:
        self._session = session
        self._professional_id = professional_id

    def get_current(self) -> Professional:
        """A própria profissional autenticada — sempre existe (é quem o
        JWT resolveu), então None aqui seria bug de outra camada."""
        professional = self._session.scalars(
            select(Professional).where(Professional.id == self._professional_id)
        ).one_or_none()
        if professional is None:
            raise LookupError(
                f"professional autenticado não encontrado: {self._professional_id}"
            )
        return professional

    def get_by_id(self, prof_id: UUID) -> Professional | None:
        return self._session.scalars(
            select(Professional).where(Professional.id == prof_id)
        ).one_or_none()

    def list_all(self) -> list[Professional]:
        return list(self._session.scalars(select(Professional)).all())

    def list_by_clinic(self, clinic_id: UUID) -> list[Professional]:
        """Quem atende na clínica: alimenta "Toda a clínica" e o "Consolidado".

        Fica de fora a conta da plataforma (não atende) e quem teve o login
        inativado, mesmo que o perfil profissional continue ativo.
        """
        return list(
            self._session.scalars(
                select(Professional)
                .join(User, User.id == Professional.user_id)
                .where(Professional.clinic_id == clinic_id)
                .where(Professional.is_active.is_(True))
                .where(User.is_active.is_(True))
                .where(User.role != PLATFORM_ROLE)
            ).all()
        )

    def get_by_weekly_summary_token(self, token: str) -> Professional | None:
        return self._session.scalars(
            select(Professional).where(Professional.weekly_summary_token == token.strip())
        ).one_or_none()

    def update_weekly_summary_settings(self, enabled: bool) -> Professional:
        prof = self.get_current()
        prof.weekly_summary_enabled = enabled
        self._session.add(prof)
        self._session.flush()
        return prof
