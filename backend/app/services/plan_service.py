"""Funcionalidades por plano: o que cada clínica vê e a tela de Planos do Super Admin."""

from dataclasses import dataclass
from uuid import UUID

from app.domain.billing.plan_features import (
    FEATURES,
    is_known_feature,
    resolve_features,
)
from app.repositories.clinic import ClinicRepository
from app.repositories.plan_repository import PlanRepository
from app.repositories.subscription_repository import SubscriptionRepository


class PlanNotFoundError(LookupError):
    pass


class UnknownFeatureError(ValueError):
    pass


@dataclass(frozen=True)
class ClinicFeatures:
    plan_id: str | None
    plan_name: str | None
    features: dict[str, bool]


class PlanService:
    def __init__(self, plan_repo: PlanRepository, sub_repo: SubscriptionRepository) -> None:
        self._plans = plan_repo
        self._subs = sub_repo

    # ------------------------------------------------------------------ clínica

    def plan_id_for_clinic(self, clinic_id: UUID) -> str | None:
        """Plano da assinatura; sem assinatura ainda, o padrão (é o que ela vai receber)."""
        sub = self._subs.get_by_clinic_id(clinic_id)
        if sub is not None:
            return sub.plan_id
        default = self._plans.get_default()
        return default.id if default else None

    def features_for_clinic(self, clinic_id: UUID | None) -> ClinicFeatures:
        """O que o plano da clínica libera. Sem clínica ou plano desconhecido: tudo ligado."""
        if clinic_id is None:
            return ClinicFeatures(None, None, resolve_features(None))
        plan_id = self.plan_id_for_clinic(clinic_id)
        plan = self._plans.get(plan_id) if plan_id else None
        if plan is None:
            # Assinatura apontando para um plano que não está na tabela (ex.: dado
            # antigo). Nunca esconder nada por causa de dado inconsistente.
            return ClinicFeatures(plan_id, None, resolve_features(None))
        return ClinicFeatures(plan.id, plan.name, resolve_features(self._plans.features_of(plan.id)))

    def is_enabled(self, clinic_id: UUID | None, feature_key: str) -> bool:
        return self.features_for_clinic(clinic_id).features.get(feature_key, True)

    # ------------------------------------------------------------- super admin

    def admin_overview(self, clinic_repo: ClinicRepository) -> dict:
        features_by_plan = self._plans.features_by_plan()
        counts = self._plans.clinic_counts()
        default = self._plans.get_default()
        plan_by_clinic = self._plans.subscription_plan_by_clinic()

        plans = [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "is_default": p.is_default,
                "clinics_count": counts.get(p.id, 0),
                "features": resolve_features(features_by_plan.get(p.id)),
            }
            for p in self._plans.list_plans()
        ]
        clinics = [
            {
                "id": c.id,
                "name": c.name,
                "is_active": c.is_active,
                # Sem assinatura ainda: recebe o padrão quando a assinatura nascer.
                "plan_id": plan_by_clinic.get(c.id) or (default.id if default else None),
                "has_subscription": c.id in plan_by_clinic,
            }
            for c in clinic_repo.list_all(limit=1000)
        ]
        return {
            "features": [
                {"key": f.key, "name": f.name, "description": f.description} for f in FEATURES
            ],
            "plans": plans,
            "clinics": clinics,
        }

    def _require_plan(self, plan_id: str):
        plan = self._plans.get(plan_id)
        if plan is None:
            raise PlanNotFoundError(f"Plano '{plan_id}' não encontrado")
        return plan

    def set_feature(self, plan_id: str, feature_key: str, enabled: bool) -> None:
        self._require_plan(plan_id)
        if not is_known_feature(feature_key):
            raise UnknownFeatureError(f"Funcionalidade '{feature_key}' não existe")
        self._plans.set_feature(plan_id, feature_key, enabled)

    def set_default(self, plan_id: str) -> None:
        self._require_plan(plan_id)
        self._plans.set_default(plan_id)

    def set_clinic_plan(self, clinic_id: UUID, plan_id: str, clinic_repo: ClinicRepository) -> None:
        """Troca só o pacote de funcionalidades. Preço e cobrança no Asaas não mudam."""
        self._require_plan(plan_id)
        if clinic_repo.get_by_id(clinic_id) is None:
            raise LookupError(f"Clínica {clinic_id} não encontrada")
        from app.repositories.coupon_repository import CouponRepository
        from app.services.billing_service import BillingService

        sub = BillingService(
            subscription_repo=self._subs,
            coupon_repo=CouponRepository(self._subs._session),
            clinic_repo=clinic_repo,
            plan_repo=self._plans,
        ).get_or_create_subscription(clinic_id)
        sub.plan_id = plan_id
        self._subs.flush()
