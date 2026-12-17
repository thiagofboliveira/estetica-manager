from datetime import UTC, datetime
from uuid import UUID

from app.core.config import settings
from app.core.supabase_admin import SupabaseAdminClient, SupabaseAdminError
from app.models.professional import Professional
from app.models.terms_acceptance import TermsAcceptance
from app.models.user import PLATFORM_ROLE, User
from app.repositories.terms_acceptance import TermsAcceptanceRepository
from app.repositories.user import UserRepository
from app.schemas.user import CURRENT_TERMS_VERSION


class UserServiceError(Exception):
    """Falha ao provisionar o usuário no Supabase Auth — distinta de
    ValueError (dado inválido), para a rota devolver o HTTP certo."""


PLATFORM_IN_CLINIC_ERROR = (
    "A conta da plataforma não pode fazer parte de uma clínica. "
    "Crie um usuário próprio para quem atende."
)


def _normalize_name(name: str) -> str:
    return " ".join(name.split()).casefold()


class UserService:
    def __init__(
        self,
        user_repo: UserRepository,
        supabase_admin: SupabaseAdminClient | None = None,
        terms_repo: TermsAcceptanceRepository | None = None,
    ) -> None:
        self._user_repo = user_repo
        # Injetável para teste (mock) — nunca instanciado aqui na falta de
        # SUPABASE_SERVICE_ROLE_KEY, mesmo motivo de SystemService.
        self._supabase_admin = supabase_admin
        self._terms_repo = terms_repo

    def list_users(self, clinic_id: UUID | None = None) -> list[User]:
        if clinic_id is not None:
            return self._user_repo.list_by_clinic(clinic_id)
        return self._user_repo.list_all()

    def get_user(self, user_id: UUID) -> User:
        user = self._user_repo.get_by_id(user_id)
        if user is None:
            raise LookupError(f"Usuário {user_id} não encontrado")
        return user

    def create_user(
        self,
        name: str,
        email: str,
        role: str = "user",
        is_superuser: bool = False,
        clinic_id: UUID | None = None,
    ) -> User:
        """Não recebe nem gera senha (mesmo motivo de SystemService.setup_root):
        o usuário é criado no Supabase Auth via convite/magic-link, e o
        MESMO UUID retornado vira User.id/Professional.id."""
        existing = self._user_repo.get_by_email(email)
        if existing is not None:
            raise ValueError(f"E-mail {email} já está em uso")
        if role == PLATFORM_ROLE and clinic_id is not None:
            raise ValueError(PLATFORM_IN_CLINIC_ERROR)
        if clinic_id is not None:
            self._ensure_no_duplicate_person(name, clinic_id)

        admin = self._supabase_admin or SupabaseAdminClient()
        normalized_email = email.lower().strip()
        try:
            user_id = admin.invite_user_by_email(
                normalized_email, redirect_to=settings.FRONTEND_URL
            )
        except SupabaseAdminError as exc:
            raise UserServiceError(str(exc)) from exc

        user = User(
            id=user_id,
            clinic_id=clinic_id,
            name=name.strip(),
            email=normalized_email,
            role=role,
            is_superuser=is_superuser,
            is_active=True,
        )
        try:
            self._user_repo.add(user)

            # Garante a criação da entidade Professional correspondente (tenant)
            from app.core.slug import generate_slug

            professional = Professional(
                id=user_id,
                clinic_id=clinic_id,
                user_id=user_id,
                name=name.strip(),
                slug=generate_slug(name, user_id),
                timezone=settings.DEFAULT_TIMEZONE,
                is_active=True,
            )
            self._user_repo._session.add(professional)
            self._user_repo.flush()
        except Exception:
            # Não deixar usuário órfão no Supabase Auth sem User/
            # Professional correspondente (mesmo motivo de setup_root).
            admin.delete_user(user_id)
            raise
        return user

    def update_user(
        self,
        user_id: UUID,
        current_user_id: UUID,
        name: str | None = None,
        email: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        is_superuser: bool | None = None,
        clinic_id: UUID | None = None,
    ) -> User:
        user = self.get_user(user_id)

        final_role = role if role is not None else user.role
        if final_role == PLATFORM_ROLE and clinic_id is not None:
            raise ValueError(PLATFORM_IN_CLINIC_ERROR)

        if is_active is False and user_id == current_user_id:
            raise ValueError("Não é permitido inativar o próprio usuário logado")

        if name is not None:
            user.name = name.strip()
        if email is not None:
            normalized = email.lower().strip()
            if normalized != user.email:
                existing = self._user_repo.get_by_email(normalized)
                if existing is not None and existing.id != user_id:
                    raise ValueError(f"E-mail {email} já está em uso por outro usuário")
                user.email = normalized
        if role is not None:
            user.role = role
        if is_active is not None:
            user.is_active = is_active
        if is_superuser is not None:
            user.is_superuser = is_superuser
        if clinic_id is not None:
            user.clinic_id = clinic_id
        if user.is_platform_account:
            # Virou (ou já era) conta da plataforma: sai da clínica junto com o
            # perfil profissional, senão continua na equipe e no link público.
            user.clinic_id = None

        # Sincroniza entidade Professional
        prof = self._user_repo._session.get(Professional, user_id)
        if prof:
            if name is not None:
                prof.name = name.strip()
            if is_active is not None:
                prof.is_active = is_active
            if clinic_id is not None:
                prof.clinic_id = clinic_id
            if user.is_platform_account:
                prof.clinic_id = None
        else:
            prof = Professional(
                id=user_id,
                clinic_id=user.clinic_id,
                user_id=user_id,
                name=user.name,
                timezone=settings.DEFAULT_TIMEZONE,
                is_active=user.is_active,
            )
            self._user_repo._session.add(prof)

        self._user_repo.flush()
        return user

    def _ensure_no_duplicate_person(self, name: str, clinic_id: UUID) -> None:
        """Uma pessoa, um login. Administradora e profissional são papéis do
        mesmo usuário: a segunda conta com o mesmo nome separava agenda e
        pacientes da mesma pessoa em dois cadastros."""
        wanted = _normalize_name(name)
        for other in self._user_repo.list_by_clinic(clinic_id):
            if other.is_active and _normalize_name(other.name) == wanted:
                raise ValueError(
                    f"{other.name.strip()} já tem acesso a esta clínica. "
                    "Para dar acesso de administradora, mude o papel dela em vez "
                    "de criar outro usuário."
                )

    def deactivate_user(self, user_id: UUID, current_user_id: UUID) -> User:
        return self.update_user(
            user_id=user_id,
            current_user_id=current_user_id,
            is_active=False,
        )

    def accept_terms(
        self,
        user_id: UUID,
        terms_version: str = CURRENT_TERMS_VERSION,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> User:
        user = self.get_user(user_id)
        now = datetime.now(UTC)
        user.terms_accepted_at = now
        user.terms_version = terms_version

        if self._terms_repo is not None:
            self._terms_repo.record_acceptance(
                user_id=user_id,
                terms_version=terms_version,
                ip_address=ip_address,
                user_agent=user_agent,
            )

        self._user_repo.flush()
        return user

    def list_terms_acceptances(self, user_id: UUID) -> list[TermsAcceptance]:
        if self._terms_repo is not None:
            return self._terms_repo.list_by_user(user_id)
        return []
