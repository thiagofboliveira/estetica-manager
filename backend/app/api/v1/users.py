from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    AdminUser,
    CurrentProfessional,
    CurrentUser,
    DbSession,
    EventSvc,
    UserSvc,
)
from app.core.phone import InvalidPhoneError, normalize_br_phone
from app.domain.events import EventName
from app.domain.payments.pix import InvalidPixKeyError, normalize_pix_key
from app.models.professional import Professional
from app.repositories.clinic import ClinicRepository
from app.repositories.professional import ProfessionalRepository
from app.schemas.payments import PixSettingsIn, PixSettingsOut
from app.schemas.user import (
    PublicProfileUpdate,
    TermsAcceptInput,
    UserCreateInput,
    UserOutput,
    UserUpdateInput,
)
from app.services.user_service import UserServiceError

router = APIRouter(prefix="/users", tags=["users"])

# Portfólio da página pública (0043): copiados 1:1 entre Professional e UserOutput.
_PORTFOLIO_FIELDS = {
    "practicing_since",
    "credentials",
    "service_area",
    "reviews_url",
    "instagram_handle",
    "address",
    "cancellation_policy",
    "payment_methods",
}


def _fill_public_profile(
    out: UserOutput, prof: Professional | None, session: Session
) -> UserOutput:
    """Campos que não estão no User (perfil público e nome da clínica): toda rota
    que devolve o usuário logado precisa deles, senão o app troca o usuário por
    uma versão sem link e sem clínica até recarregar a página."""
    if out.clinic_id is not None:
        clinic = ClinicRepository(session).get_by_id(out.clinic_id)
        out.clinic_name = clinic.name if clinic else None
    if prof is None:
        return out
    out.slug = prof.slug
    out.bio = prof.bio
    out.avatar_url = prof.avatar_url
    out.specialty = prof.specialty
    for field in _PORTFOLIO_FIELDS:
        setattr(out, field, getattr(prof, field))
    out.phone = prof.phone
    return out


@router.get("/me", response_model=UserOutput)
def get_current_user_profile(
    user: CurrentUser,
    session: DbSession,
    professional_id: CurrentProfessional,
    events: EventSvc,
) -> UserOutput:
    """Retorna os dados do usuário autenticado na sessão atual, incluindo slug da agenda pública."""
    events.track_first(EventName.FIRST_LOGIN)
    out = UserOutput.model_validate(user)
    prof = ProfessionalRepository(session, professional_id).get_by_id(professional_id)

    # A conta da plataforma não atende: não ganha link público.
    if prof and not prof.slug and not user.is_platform_account:
        from uuid import uuid4

        from app.core.slug import generate_slug

        candidate_slug = generate_slug(prof.name, prof.id)
        stmt = select(Professional).where(
            Professional.slug == candidate_slug, Professional.id != professional_id
        )
        if session.scalars(stmt).first():
            candidate_slug = f"{candidate_slug}-{uuid4().hex[:4]}"
        prof.slug = candidate_slug
        session.flush()

    return _fill_public_profile(out, prof, session)


@router.patch("/me/public-profile", response_model=UserOutput)
def update_public_profile(
    body: PublicProfileUpdate,
    user: CurrentUser,
    session: DbSession,
    professional_id: CurrentProfessional,
) -> UserOutput:
    """Atualiza o link público (slug), bio, foto/logo e especialidade da profissional."""
    prof_repo = ProfessionalRepository(session, professional_id)
    prof = prof_repo.get_by_id(professional_id)
    if not prof:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Perfil de profissional não encontrado",
        )

    if body.slug is not None:
        # A conta da plataforma não atende: um link público dela aparecia para
        # pacientes reais como um perfil falso dentro da clínica.
        if user.is_platform_account:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A conta da plataforma não tem página de agendamento.",
            )
        clean_slug = body.slug.strip().lower()
        # Valida se slug já está em uso por outro profissional
        stmt = select(Professional).where(
            Professional.slug == clean_slug, Professional.id != professional_id
        )
        existing = session.scalars(stmt).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Este link de agendamento já está em uso. Por favor escolha outro.",
            )
        prof.slug = clean_slug

    if body.bio is not None:
        prof.bio = body.bio.strip()

    if body.avatar_url is not None:
        prof.avatar_url = body.avatar_url.strip() or None

    if body.specialty is not None:
        prof.specialty = body.specialty.strip() or None

    if "phone" in body.model_fields_set:
        raw = (body.phone or "").strip()
        if not raw:
            prof.phone = None
        else:
            try:
                prof.phone = normalize_br_phone(raw)
            except InvalidPhoneError:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="WhatsApp inválido: use DDD + número, ex.: (31) 98765-4321.",
                ) from None

    for field in _PORTFOLIO_FIELDS & body.model_fields_set:
        value = getattr(body, field)
        if isinstance(value, str):
            value = value.strip() or None
        setattr(prof, field, value)

    session.flush()

    return _fill_public_profile(UserOutput.model_validate(user), prof, session)


@router.post("/me/accept-terms", response_model=UserOutput)
def accept_terms(
    body: TermsAcceptInput,
    user: CurrentUser,
    service: UserSvc,
    request: Request,
    session: DbSession,
    professional_id: CurrentProfessional,
) -> UserOutput:
    """Registra formalmente o aceite dos Termos de Uso e DPA/LGPD pelo usuário (G-10)."""
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    updated_user = service.accept_terms(
        user_id=user.id,
        terms_version=body.terms_version,
        ip_address=ip,
        user_agent=user_agent,
    )
    # Antes devolvia o usuário sem slug e sem o perfil público: o app trocava o
    # usuário por esta resposta e a profissional "perdia" o link até recarregar.
    prof = ProfessionalRepository(session, professional_id).get_by_id(professional_id)
    return _fill_public_profile(UserOutput.model_validate(updated_user), prof, session)



def _is_platform_admin(user) -> bool:
    return user.role == "superadmin" or user.is_superuser


def _outside_admin_team(admin, target) -> bool:
    """A conta da plataforma não é da equipe: a admin da clínica não a edita."""
    if target.is_platform_account and not _is_platform_admin(admin):
        return True
    return admin.clinic_id is not None and target.clinic_id != admin.clinic_id


def _guard_role_assignment(admin, role: str | None, target_id=None) -> None:
    """Só super admin concede o papel `superadmin`; ninguém altera o próprio papel."""
    if role is None:
        return
    if role == "superadmin" and not _is_platform_admin(admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas Super Admin pode conceder o papel de Super Admin",
        )
    if target_id is not None and target_id == admin.id and role != admin.role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Não é permitido alterar o próprio papel",
        )


@router.get("", response_model=list[UserOutput])
def list_users(admin: AdminUser, service: UserSvc) -> list[UserOutput]:
    """Lista os usuários da clínica do administrador. Exige permissão de administrador."""
    users = service.list_users(clinic_id=admin.clinic_id)
    return [UserOutput.model_validate(u) for u in users]


@router.post("", response_model=UserOutput, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreateInput,
    admin: AdminUser,
    service: UserSvc,
) -> UserOutput:
    """Cria um novo usuário na clínica do administrador. Exige permissão de administrador."""
    _guard_role_assignment(admin, body.role)
    target_clinic_id = (
        admin.clinic_id if admin.clinic_id is not None else body.clinic_id
    )
    try:
        user = service.create_user(
            name=body.name,
            email=body.email,
            role=body.role,
            is_superuser=body.is_superuser if admin.is_superuser else False,
            clinic_id=target_clinic_id,
        )
        return UserOutput.model_validate(user)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except UserServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.put("/{user_id}", response_model=UserOutput)
def update_user(
    user_id: UUID,
    body: UserUpdateInput,
    admin: AdminUser,
    service: UserSvc,
) -> UserOutput:
    """Atualiza dados, papel ou status de um usuário. Exige permissão de administrador."""
    _guard_role_assignment(admin, body.role, user_id)
    try:
        target = service.get_user(user_id)
        if _outside_admin_team(admin, target):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuário não encontrado na clínica",
            )

        user = service.update_user(
            user_id=user_id,
            current_user_id=admin.id,
            name=body.name,
            role=body.role,
            is_active=body.is_active,
            is_superuser=body.is_superuser if admin.is_superuser else None,
            clinic_id=body.clinic_id if admin.is_superuser else None,
        )
        return UserOutput.model_validate(user)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.delete("/{user_id}", response_model=UserOutput)
def deactivate_user(
    user_id: UUID,
    admin: AdminUser,
    service: UserSvc,
) -> UserOutput:
    """Inativa o acesso de um usuário. Não permite inativar a própria conta autenticada."""
    try:
        target = service.get_user(user_id)
        if _outside_admin_team(admin, target):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuário não encontrado na clínica",
            )

        user = service.deactivate_user(
            user_id=user_id,
            current_user_id=admin.id,
        )
        return UserOutput.model_validate(user)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/me/pix", response_model=PixSettingsOut)
def get_pix_settings(session: DbSession, professional_id: CurrentProfessional) -> PixSettingsOut:
    """Chave Pix usada para gerar o "copia e cola" da cobrança."""
    prof = ProfessionalRepository(session, professional_id).get_by_id(professional_id)
    return PixSettingsOut(pix_key=prof.pix_key if prof else None)


@router.put("/me/pix", response_model=PixSettingsOut)
def set_pix_settings(
    body: PixSettingsIn, session: DbSession, professional_id: CurrentProfessional
) -> PixSettingsOut:
    prof = ProfessionalRepository(session, professional_id).get_by_id(professional_id)
    if prof is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Perfil de profissional não encontrado")
    raw = (body.pix_key or "").strip()
    if not raw:
        prof.pix_key = None
    else:
        try:
            prof.pix_key = normalize_pix_key(raw)
        except InvalidPixKeyError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    session.flush()
    return PixSettingsOut(pix_key=prof.pix_key)
