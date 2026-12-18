from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from app.api.deps import (
    GlobalSuperAdminUser,
    SystemClinicSvc,
    SystemDbSession,
    SystemUserSvc,
)
from app.core.config import settings
from app.models.impersonation_audit import ImpersonationAudit
from app.repositories.assistant import clinic_ai_usage
from app.repositories.clinic import ClinicRepository
from app.repositories.saas_metrics_repository import PlatformMetricsRepository
from app.repositories.user import UserRepository
from app.schemas.assistant import AssistantAiSettingsIn, AssistantAiSettingsOut
from app.schemas.clinic import ClinicCreateInput, ClinicOutput, ClinicUpdateInput
from app.schemas.saas_metrics import ImpersonationActionOut, SaasMetricsOut
from app.schemas.user import UserCreateInput, UserOutput, UserUpdateInput
from app.services.ai_providers import build_assistant_provider
from app.services.assistant_ai_service import month_start_utc
from app.services.saas_metrics_service import SaasMetricsService
from app.services.user_service import UserServiceError

router = APIRouter(prefix="/super-admin", tags=["super-admin"])


# ==============================================================================
# Endpoints de Plataforma — Clínicas ([BACK-08])
# ==============================================================================


@router.get("/clinics", response_model=list[ClinicOutput])
def list_all_clinics(
    _superadmin: GlobalSuperAdminUser,
    service: SystemClinicSvc,
    session: SystemDbSession,
) -> list[ClinicOutput]:
    """Lista as clínicas com total de usuários e o estado da assinatura.

    O estado vem da mesma regra das Métricas e do painel da clínica
    (`subscription_state`), não do campo livre `clinics.plan`."""
    states = SaasMetricsService(PlatformMetricsRepository(session)).states_by_clinic(
        datetime.now(UTC)
    )
    out = []
    for c in service.list_clinics():
        state = states.get(c["id"])
        out.append(
            ClinicOutput(
                **c,
                subscription_status=state.code if state else None,
                has_access=state.has_access if state else None,
            )
        )
    return out


@router.post(
    "/clinics", response_model=ClinicOutput, status_code=status.HTTP_201_CREATED
)
def create_clinic(
    body: ClinicCreateInput,
    _superadmin: GlobalSuperAdminUser,
    service: SystemClinicSvc,
) -> ClinicOutput:
    """Cria uma nova clínica (tenant) na plataforma SaaS."""
    clinic = service.create_clinic(
        name=body.name,
        document=body.document,
        phone=body.phone,
        email=body.email,
        plan=body.plan,
        free_pass=body.free_pass,
    )
    return ClinicOutput(
        id=clinic.id,
        name=clinic.name,
        document=clinic.document,
        phone=clinic.phone,
        email=clinic.email,
        plan=clinic.plan,
        is_active=clinic.is_active,
        free_pass=clinic.free_pass,
        users_count=0,
        created_at=clinic.created_at,
        updated_at=clinic.updated_at,
    )


@router.get("/clinics/{clinic_id}", response_model=ClinicOutput)
def get_clinic_detail(
    clinic_id: UUID,
    _superadmin: GlobalSuperAdminUser,
    service: SystemClinicSvc,
) -> ClinicOutput:
    """Retorna os detalhes de uma clínica."""
    try:
        clinic = service.get_clinic(clinic_id)
        users_count = service._clinic_repo.count_users(clinic.id)
        return ClinicOutput(
            id=clinic.id,
            name=clinic.name,
            document=clinic.document,
            phone=clinic.phone,
            email=clinic.email,
            plan=clinic.plan,
            is_active=clinic.is_active,
            free_pass=clinic.free_pass,
            users_count=users_count,
            created_at=clinic.created_at,
            updated_at=clinic.updated_at,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.put("/clinics/{clinic_id}", response_model=ClinicOutput)
def update_clinic(
    clinic_id: UUID,
    body: ClinicUpdateInput,
    _superadmin: GlobalSuperAdminUser,
    service: SystemClinicSvc,
) -> ClinicOutput:
    """Atualiza dados, plano ou status de uma clínica."""
    try:
        clinic = service.update_clinic(
            clinic_id=clinic_id,
            name=body.name,
            document=body.document,
            phone=body.phone,
            email=body.email,
            plan=body.plan,
            is_active=body.is_active,
            free_pass=body.free_pass,
        )
        users_count = service._clinic_repo.count_users(clinic.id)
        return ClinicOutput(
            id=clinic.id,
            name=clinic.name,
            document=clinic.document,
            phone=clinic.phone,
            email=clinic.email,
            plan=clinic.plan,
            is_active=clinic.is_active,
            free_pass=clinic.free_pass,
            users_count=users_count,
            created_at=clinic.created_at,
            updated_at=clinic.updated_at,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete("/clinics/{clinic_id}", response_model=ClinicOutput)
def deactivate_clinic(
    clinic_id: UUID,
    _superadmin: GlobalSuperAdminUser,
    service: SystemClinicSvc,
) -> ClinicOutput:
    """Inativa uma clínica na plataforma."""
    try:
        clinic = service.deactivate_clinic(clinic_id)
        users_count = service._clinic_repo.count_users(clinic.id)
        return ClinicOutput(
            id=clinic.id,
            name=clinic.name,
            document=clinic.document,
            phone=clinic.phone,
            email=clinic.email,
            plan=clinic.plan,
            is_active=clinic.is_active,
            free_pass=clinic.free_pass,
            users_count=users_count,
            created_at=clinic.created_at,
            updated_at=clinic.updated_at,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


# ==============================================================================
# Assistente da página pública com IA, por clínica (DEC-08)
# ==============================================================================

_PLATFORM_TZ = "America/Sao_Paulo"


def _assistant_ai_out(session: SystemDbSession, clinic_id: UUID) -> AssistantAiSettingsOut:
    clinic = ClinicRepository(session).get_by_id(clinic_id)
    if clinic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clínica não encontrada.")
    usage = clinic_ai_usage(session, clinic_id, month_start_utc(_PLATFORM_TZ))
    return AssistantAiSettingsOut(
        clinic_id=clinic.id,
        enabled=clinic.assistant_ai_enabled,
        monthly_cap=clinic.assistant_ai_monthly_cap,
        month_answered=usage["answered"],
        month_not_answered=usage["not_answered"],
        month_sensitive=usage["sensitive"],
        month_tokens_in=usage["tokens_in"],
        month_tokens_out=usage["tokens_out"],
        provider_configured=build_assistant_provider(settings) is not None,
    )


@router.get("/clinics/{clinic_id}/assistant-ai", response_model=AssistantAiSettingsOut)
def get_clinic_assistant_ai(
    clinic_id: UUID,
    _superadmin: GlobalSuperAdminUser,
    session: SystemDbSession,
) -> AssistantAiSettingsOut:
    """Estado da IA do assistente da clínica e o uso do mês."""
    return _assistant_ai_out(session, clinic_id)


@router.put("/clinics/{clinic_id}/assistant-ai", response_model=AssistantAiSettingsOut)
def update_clinic_assistant_ai(
    clinic_id: UUID,
    body: AssistantAiSettingsIn,
    _superadmin: GlobalSuperAdminUser,
    session: SystemDbSession,
) -> AssistantAiSettingsOut:
    """Liga/desliga a IA do assistente e ajusta o teto mensal de respostas."""
    clinic = ClinicRepository(session).get_by_id(clinic_id)
    if clinic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clínica não encontrada.")
    if body.enabled is not None:
        clinic.assistant_ai_enabled = body.enabled
    if body.monthly_cap is not None:
        clinic.assistant_ai_monthly_cap = body.monthly_cap
    session.flush()
    return _assistant_ai_out(session, clinic_id)


# ==============================================================================
# Endpoints de Plataforma — Usuários Globais ([BACK-09])
# ==============================================================================


@router.get("/users", response_model=list[UserOutput])
def list_global_users(
    _superadmin: GlobalSuperAdminUser,
    user_service: SystemUserSvc,
    clinic_service: SystemClinicSvc,
) -> list[UserOutput]:
    """Lista todos os usuários da plataforma com mapeamento do nome da clínica."""
    users = user_service.list_users()
    clinics_map = {c["id"]: c["name"] for c in clinic_service.list_clinics()}

    result = []
    for u in users:
        c_name = clinics_map.get(u.clinic_id) if u.clinic_id else None
        result.append(
            UserOutput(
                id=u.id,
                clinic_id=u.clinic_id,
                clinic_name=c_name,
                name=u.name,
                email=u.email,
                role=u.role,
                is_superuser=u.is_superuser,
                is_active=u.is_active,
                created_at=u.created_at,
                updated_at=u.updated_at,
            )
        )
    return result


@router.post("/users", response_model=UserOutput, status_code=status.HTTP_201_CREATED)
def create_global_user(
    body: UserCreateInput,
    _superadmin: GlobalSuperAdminUser,
    user_service: SystemUserSvc,
) -> UserOutput:
    """Cria um novo usuário na plataforma vinculando-o à clínica informada."""
    try:
        user = user_service.create_user(
            name=body.name,
            email=body.email,
            role=body.role,
            is_superuser=body.is_superuser,
            clinic_id=body.clinic_id,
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


@router.put("/users/{user_id}", response_model=UserOutput)
def update_global_user(
    user_id: UUID,
    body: UserUpdateInput,
    superadmin: GlobalSuperAdminUser,
    user_service: SystemUserSvc,
) -> UserOutput:
    """Atualiza dados, papel ou transfere a clínica de qualquer usuário."""
    try:
        user = user_service.update_user(
            user_id=user_id,
            current_user_id=superadmin.id,
            name=body.name,
            email=body.email,
            role=body.role,
            is_active=body.is_active,
            is_superuser=body.is_superuser,
            clinic_id=body.clinic_id,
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


# ==============================================================================
# "Ver como" — auditoria. O acesso em si é o header X-Impersonate-User
# (app/core/security.py); este endpoint registra o início da visão.
# ==============================================================================


class ImpersonationStartInput(BaseModel):
    target_user_id: UUID


@router.post("/impersonation", status_code=status.HTTP_204_NO_CONTENT)
def start_impersonation(
    body: ImpersonationStartInput,
    superadmin: GlobalSuperAdminUser,
    session: SystemDbSession,
) -> None:
    """Registra que o Super Admin passou a ver como outro usuário.

    Sessão de plataforma (sem tenant): o alvo costuma ser de OUTRA clínica, que
    o RLS esconderia de uma sessão de tenant.
    """
    if UserRepository(session).get_by_id(body.target_user_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    session.add(ImpersonationAudit(actor_id=superadmin.id, target_id=body.target_user_id))


@router.get("/impersonation-actions", response_model=list[ImpersonationActionOut])
def list_impersonation_actions(
    _superadmin: GlobalSuperAdminUser,
    session: SystemDbSession,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[ImpersonationActionOut]:
    """O que o Super Admin alterou sob "Entrar como" (RS-02), mais recentes primeiro.

    Método, caminho (sem query string), status e o nome de quem fez e de quem era a
    conta, para a tela montar uma frase comum. Nunca corpo nem dado de paciente.
    """
    rows = PlatformMetricsRepository(session).list_impersonation_actions(
        limit=limit, offset=offset
    )
    return [
        ImpersonationActionOut(
            id=r.action.id,
            actor_id=r.action.actor_id,
            actor_name=r.actor_name,
            target_id=r.action.target_id,
            target_name=r.target_name,
            method=r.action.method,
            path=r.action.path,
            status_code=r.action.status_code,
            created_at=r.action.created_at,
        )
        for r in rows
    ]


# ==============================================================================
# Métricas do negócio SaaS (RS-01)
# ==============================================================================


@router.get("/saas-metrics", response_model=SaasMetricsOut)
def get_saas_metrics(
    _superadmin: GlobalSuperAdminUser,
    session: SystemDbSession,
) -> SaasMetricsOut:
    """MRR, status de assinatura, atividade dos últimos 30 dias e risco por clínica."""
    return SaasMetricsService(PlatformMetricsRepository(session)).compute(datetime.now(UTC))
