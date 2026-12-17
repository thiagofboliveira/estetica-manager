import { useMutation, useQuery } from "@tanstack/react-query";
import { CACHE, queryClient } from "@/lib/query/client";
import { invalidateAfterScheduling } from "@/lib/query/invalidation";
import { qk } from "@/lib/query/keys";
import {
  bookingsApi,
  sessionsApi,
  type BookingCreateInput,
  type BookingUpdateInput,
  type SessionUpdateInput,
} from "./api";

/** `to = null`: todos os atendimentos a partir de `from`, sem limite final.
 *  `to = ""` (período personalizado ainda sem data) segue desabilitando a consulta. */
export function useAgenda(
  from: string,
  to: string | null,
  options?: { scope?: "me" | "clinic"; professional_id?: string },
) {
  return useQuery({
    queryKey: qk.sessionsRange(from, to, options),
    queryFn: () => sessionsApi.getAgenda(from, to, options),
    ...CACHE.MONEY,
    enabled: Boolean(from) && to !== "",
  });
}

export function useOpenPackages() {
  return useQuery({
    queryKey: qk.packagesOpen(),
    queryFn: () => sessionsApi.getOpenPackages(),
    ...CACHE.MONEY,
  });
}

export function useScheduleSession() {
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: SessionUpdateInput }) =>
      sessionsApi.updateSession(id, payload),
    onSuccess: async () => {
      await invalidateAfterScheduling();
    },
  });
}

export function useCreateBooking() {
  return useMutation({
    mutationFn: (payload: BookingCreateInput) => bookingsApi.create(payload),
    onSuccess: async () => {
      await invalidateAfterScheduling();
    },
  });
}

export function useUpdateBooking() {
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: BookingUpdateInput }) =>
      bookingsApi.update(id, payload),
    onSuccess: async () => {
      await invalidateAfterScheduling();
    },
  });
}

export function useFreeSlots(date: string, procedureId?: string, excludeItemId?: string) {
  return useQuery({
    queryKey: [...qk.freeSlots(date, procedureId), excludeItemId ?? null],
    queryFn: () => sessionsApi.getFreeSlots(date, procedureId, excludeItemId),
    ...CACHE.MONEY,
    enabled: Boolean(date),
  });
}

export function useUnconfirmedSessions() {
  return useQuery({
    queryKey: [...qk.sessions(), "unconfirmed"],
    queryFn: () => sessionsApi.getUnconfirmed(),
    refetchInterval: 5 * 60 * 1000,
    ...CACHE.MONEY,
  });
}

/** Novos agendamentos aguardando confirmação. Sob qk.sessions(): invalida junto com a agenda. */
export function usePendingBookings() {
  return useQuery({
    queryKey: [...qk.sessions(), "pending-bookings"],
    queryFn: () => bookingsApi.listPending(),
    refetchInterval: 60 * 1000,
    refetchOnWindowFocus: true,
    // Lista de pendências, não dinheiro: AppLayout (alerta) e Início (cartão) a leem ao
    // mesmo tempo; com staleTime 0 cada montagem disparava outra chamada (RB-18).
    staleTime: 30 * 1000,
  });
}

/** Atendimentos passados sem desfecho. Sob qk.sessions(): invalida junto com a agenda. */
export function useAwaitingOutcome() {
  return useQuery({
    queryKey: [...qk.sessions(), "awaiting-outcome"],
    queryFn: () => sessionsApi.getAwaitingOutcome(),
    ...CACHE.MONEY,
  });
}

export function useConfirmSession() {
  return useMutation({
    mutationFn: (item: { session_id: string; type: "SESSION" | "BOOKING" }) =>
      sessionsApi.confirmItem(item),
    onMutate: async (item) => {
      await queryClient.cancelQueries({ queryKey: [...qk.sessions(), "unconfirmed"] });
      const previousData = queryClient.getQueryData([...qk.sessions(), "unconfirmed"]);
      queryClient.setQueryData(
        [...qk.sessions(), "unconfirmed"],
        (old: any[] | undefined) =>
          old?.map(s =>
            s.session_id === item.session_id
              ? { ...s, confirmed_at: new Date().toISOString() }
              : s
          )
      );
      return { previousData };
    },
    onError: (_err, _item, context) => {
      if (context?.previousData) {
        queryClient.setQueryData([...qk.sessions(), "unconfirmed"], context.previousData);
      }
    },
    onSettled: async () => {
      await invalidateAfterScheduling();
    },
  });
}
