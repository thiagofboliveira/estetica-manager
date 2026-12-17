import { api } from "@/lib/http/client";

/** Funcionalidades que o Super Admin liga ou desliga por plano. */
export type FeatureKey = "stock" | "vip_club";

export interface ClinicFeatures {
  plan_id: string | null;
  plan_name: string | null;
  features: Record<string, boolean>;
}

export interface FeatureDefinition {
  key: FeatureKey;
  name: string;
  description: string;
}

export interface PlanAdmin {
  id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  clinics_count: number;
  features: Record<string, boolean>;
}

export interface PlanClinic {
  id: string;
  name: string;
  is_active: boolean;
  plan_id: string;
  has_subscription: boolean;
}

export interface PlansOverview {
  features: FeatureDefinition[];
  plans: PlanAdmin[];
  clinics: PlanClinic[];
}

export const getMyPlanFeatures = () => api.get<ClinicFeatures>("/plan-features/me");

export const getPlansOverview = () => api.get<PlansOverview>("/super-admin/plans");

export const setPlanFeature = (planId: string, feature: FeatureKey, enabled: boolean) =>
  api.put<PlansOverview>(
    `/super-admin/plans/${encodeURIComponent(planId)}/features/${feature}`,
    { enabled },
  );

export const setDefaultPlan = (planId: string) =>
  api.put<PlansOverview>(`/super-admin/plans/${encodeURIComponent(planId)}/default`, {});

export const setClinicPlan = (clinicId: string, planId: string) =>
  api.put<PlansOverview>(`/super-admin/plans/clinics/${clinicId}`, { plan_id: planId });
