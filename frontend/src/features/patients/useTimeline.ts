import { useInfiniteQuery } from "@tanstack/react-query";
import { CACHE } from "@/lib/query/client";
import { qk } from "@/lib/query/keys";
import { timelineApi } from "./timelineApi";

export function usePatientTimeline(patientId: string, enabled = true) {
  return useInfiniteQuery({
    queryKey: [...qk.patientDetail(patientId), "timeline"] as const,
    queryFn: ({ pageParam }) => timelineApi.get(patientId, pageParam),
    initialPageParam: 0,
    getNextPageParam: (last) => (last.has_more ? last.offset + last.limit : undefined),
    enabled: Boolean(patientId) && enabled,
    // Há valores em R$ na linha do tempo: nunca de cache velho.
    ...CACHE.MONEY,
  });
}
