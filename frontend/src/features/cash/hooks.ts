import { useQuery } from "@tanstack/react-query";
import { CACHE } from "@/lib/query/client";
import { qk } from "@/lib/query/keys";
import { cashApi } from "./api";

/** Dinheiro: sempre fresco, e sob qk.financial() para a venda nova invalidar o caixa junto (I1/I7). */
export function useCashDay(date: string) {
  return useQuery({
    queryKey: [...qk.financial(), "cash-day", date],
    queryFn: () => cashApi.getDay(date),
    ...CACHE.MONEY,
  });
}
