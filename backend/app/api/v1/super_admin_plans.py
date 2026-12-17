"""Tela de Planos do Super Admin: funcionalidades ligadas por plano.

Arquivo separado de `super_admin.py` de propósito: as rotas de clínicas e
usuários mudam com frequência e isto aqui não depende delas.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.api.deps import GlobalSuperAdminUser, SystemDbSession, SystemPlanSvc
from app.repositories.clinic import ClinicRepository
from app.schemas.plan import ClinicPlanInput, PlanFeatureToggleInput, PlansOverviewOut
from app.services.plan_service import PlanNotFoundError, UnknownFeatureError

router = APIRouter(prefix="/super-admin/plans", tags=["super-admin"])


def _overview(plans: SystemPlanSvc, session: SystemDbSession) -> PlansOverviewOut:
    return PlansOverviewOut(**plans.admin_overview(ClinicRepository(session)))


@router.get("", response_model=PlansOverviewOut)
def list_plans(
    _superadmin: GlobalSuperAdminUser,
    plans: SystemPlanSvc,
    session: SystemDbSession,
) -> PlansOverviewOut:
    """Planos, o que cada um libera e o plano de cada clínica."""
    return _overview(plans, session)


@router.put("/{plan_id}/features/{feature_key}", response_model=PlansOverviewOut)
def toggle_plan_feature(
    plan_id: str,
    feature_key: str,
    body: PlanFeatureToggleInput,
    _superadmin: GlobalSuperAdminUser,
    plans: SystemPlanSvc,
    session: SystemDbSession,
) -> PlansOverviewOut:
    """Liga ou desliga uma funcionalidade em todas as clínicas do plano."""
    try:
        plans.set_feature(plan_id, feature_key, body.enabled)
    except PlanNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except UnknownFeatureError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return _overview(plans, session)


@router.put("/{plan_id}/default", response_model=PlansOverviewOut)
def set_default_plan(
    plan_id: str,
    _superadmin: GlobalSuperAdminUser,
    plans: SystemPlanSvc,
    session: SystemDbSession,
) -> PlansOverviewOut:
    """Plano que as clínicas novas recebem."""
    try:
        plans.set_default(plan_id)
    except PlanNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return _overview(plans, session)


@router.put("/clinics/{clinic_id}", response_model=PlansOverviewOut)
def set_clinic_plan(
    clinic_id: UUID,
    body: ClinicPlanInput,
    _superadmin: GlobalSuperAdminUser,
    plans: SystemPlanSvc,
    session: SystemDbSession,
) -> PlansOverviewOut:
    """Muda o plano de uma clínica. Preço e cobrança no Asaas não mudam."""
    try:
        plans.set_clinic_plan(clinic_id, body.plan_id, ClinicRepository(session))
    except LookupError as exc:  # plano ou clínica
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return _overview(plans, session)
