from uuid import UUID

from pydantic import Field

from app.schemas.base import InputSchema, OutputSchema


class ClinicFeaturesOut(OutputSchema):
    """O que o plano da clínica da conta logada libera (as telas da clínica leem isto)."""

    plan_id: str | None
    plan_name: str | None
    features: dict[str, bool]


class FeatureDefinitionOut(OutputSchema):
    key: str
    name: str
    description: str


class PlanAdminOut(OutputSchema):
    id: str
    name: str
    description: str | None
    is_default: bool
    clinics_count: int
    features: dict[str, bool]


class PlanClinicOut(OutputSchema):
    id: UUID
    name: str
    is_active: bool
    plan_id: str | None
    has_subscription: bool


class PlansOverviewOut(OutputSchema):
    features: list[FeatureDefinitionOut]
    plans: list[PlanAdminOut]
    clinics: list[PlanClinicOut]


class PlanFeatureToggleInput(InputSchema):
    enabled: bool


class ClinicPlanInput(InputSchema):
    plan_id: str = Field(min_length=1, max_length=50)
