import { useMutation, useQuery } from "@tanstack/react-query";
import { CACHE, queryClient } from "@/lib/query/client";
import { qk } from "@/lib/query/keys";
import { variableExpensesApi } from "./api";

const key = [...qk.financial(), "variable-expenses"] as const;

/** Despesa mexe no caixa do dia: invalida tudo sob qk.financial(). */
async function invalidate() {
  await queryClient.invalidateQueries({ queryKey: qk.financial() });
}

export function useVariableExpenses(month: string) {
  return useQuery({
    queryKey: [...key, month],
    queryFn: () => variableExpensesApi.list(month),
    ...CACHE.MONEY,
  });
}

export function useCreateVariableExpense() {
  return useMutation({ mutationFn: variableExpensesApi.create, onSuccess: invalidate });
}

export function useDeleteVariableExpense() {
  return useMutation({ mutationFn: variableExpensesApi.remove, onSuccess: invalidate });
}
