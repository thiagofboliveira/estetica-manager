import { useQuery } from "@tanstack/react-query";
import { CACHE } from "@/lib/query/client";
import { qk } from "@/lib/query/keys";
import { getMyPlanFeatures, type FeatureKey } from "./planFeaturesApi";

/**
 * O que o plano da clínica libera. Enquanto carrega ou se a chamada falhar,
 * tudo conta como ligado: esconder algo de quem paga por engano é pior do que
 * mostrar por um instante a quem não tem — o back-end barra de qualquer jeito.
 */
export function usePlanFeatures() {
  const query = useQuery({
    queryKey: qk.planFeatures(),
    queryFn: getMyPlanFeatures,
    ...CACHE.SETTINGS,
  });
  const features = query.data?.features;
  return {
    planName: query.data?.plan_name ?? null,
    isLoading: query.isLoading,
    isEnabled: (key: FeatureKey) => features?.[key] !== false,
  };
}

export function useFeatureEnabled(key: FeatureKey) {
  return usePlanFeatures().isEnabled(key);
}
