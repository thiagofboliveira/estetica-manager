from fastapi import APIRouter

from app.api.deps import CurrentUser, PlanSvc
from app.domain.billing.plan_features import resolve_features
from app.schemas.plan import ClinicFeaturesOut

router = APIRouter(prefix="/plan-features", tags=["plan-features"])


@router.get("/me", response_model=ClinicFeaturesOut)
def my_plan_features(user: CurrentUser, plans: PlanSvc) -> ClinicFeaturesOut:
    """Funcionalidades que o plano da clínica libera. O menu e as telas leem isto.

    Super Admin vê tudo (a API também não bloqueia para ele)."""
    if user.role == "superadmin" or user.is_superuser:
        return ClinicFeaturesOut(plan_id=None, plan_name=None, features=resolve_features(None))
    result = plans.features_for_clinic(user.clinic_id)
    return ClinicFeaturesOut(
        plan_id=result.plan_id, plan_name=result.plan_name, features=result.features
    )
