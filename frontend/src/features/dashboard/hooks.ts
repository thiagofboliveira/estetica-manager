import { useQuery } from "@tanstack/react-query";
import { qk } from "@/lib/query/keys";
import { CACHE } from "@/lib/query/client";
import { dashboardApi, type DashboardParams, type ProcedureRankingParams } from "./api";

/**
 * `reuseLoaded`: quem monta DEPOIS de a tela já ter carregado este mesmo dashboard (um cartão
 * filho) reaproveita o dado recém-chegado em vez de pedir de novo (com staleTime 0, o Início
 * fazia /dashboard em dobro). Não é cache velho: a venda nova invalida a consulta e todos
 * os observadores ativos refazem a chamada normalmente.
 */
export function useDashboard(params: DashboardParams, options?: { reuseLoaded?: boolean }) {
  return useQuery({
    queryKey: qk.dashboard(params),
    queryFn: () => dashboardApi.get(params),
    ...CACHE.MONEY,
    refetchOnMount: options?.reuseLoaded ? false : true,
    enabled: params.period !== "custom" || Boolean(params.date_from && params.date_to),
  });
}

export function useProcedureRanking(params: ProcedureRankingParams) {
  return useQuery({
    queryKey: qk.procedureRanking(params),
    queryFn: () => dashboardApi.getProcedureRanking(params),
    ...CACHE.MONEY,
    enabled: params.period !== "custom" || Boolean(params.date_from && params.date_to),
  });
}

export function useExpensesByCategory(params?: { scope?: "me" | "clinic"; professional_id?: string }) {
  return useQuery({
    queryKey: qk.expensesByCategory(params),
    queryFn: () => dashboardApi.getExpensesByCategory(params),
    ...CACHE.SETTINGS,
  });
}

export function useROI(params: DashboardParams) {
  return useQuery({
    queryKey: qk.roi(params),
    queryFn: () => dashboardApi.getRoi(params),
    ...CACHE.MONEY,
    enabled: params.period === "this_month" || params.period === "last_month",
  });
}

export function useMonthlySeries(params: {
  months: number;
  scope?: "me" | "clinic";
  professional_id?: string;
}) {
  return useQuery({
    queryKey: qk.monthlySeries(params),
    queryFn: () => dashboardApi.getMonthlySeries(params),
    ...CACHE.MONEY,
  });
}
