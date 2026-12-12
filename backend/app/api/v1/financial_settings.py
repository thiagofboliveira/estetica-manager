from fastapi import APIRouter

from app.api.deps import FinancialSettingsSvc, GoalSuggestionSvc
from app.schemas.financial_settings import (
    FinancialSettingsOut,
    FinancialSettingsUpdate,
    GoalSuggestionOut,
)

router = APIRouter(prefix="/financial-settings", tags=["financial-settings"])


@router.get("", response_model=FinancialSettingsOut)
def get_financial_settings(svc: FinancialSettingsSvc) -> FinancialSettingsOut:
    return FinancialSettingsOut.model_validate(svc.get_or_create_default())


@router.patch("", response_model=FinancialSettingsOut)
def update_financial_settings(
    payload: FinancialSettingsUpdate, svc: FinancialSettingsSvc
) -> FinancialSettingsOut:
    return FinancialSettingsOut.model_validate(svc.update(payload))


@router.get("/goal-suggestion", response_model=GoalSuggestionOut)
def get_goal_suggestion(svc: GoalSuggestionSvc) -> GoalSuggestionOut:
    """RN-04: meta do mês sugerida pelo histórico, no lugar de valores fixos."""
    r = svc.suggest()
    return GoalSuggestionOut(
        suggested_goal=r.suggested_goal,
        average_revenue=r.average_revenue,
        months_used=r.months_used,
    )
