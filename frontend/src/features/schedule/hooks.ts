import { useMutation, useQuery } from "@tanstack/react-query";
import { CACHE, queryClient } from "@/lib/query/client";
import { qk } from "@/lib/query/keys";
import { scheduleApi, type WorkDay } from "./api";

const key = [...qk.all, "schedule"] as const;

/** Horário e bloqueios mudam quais horários a agenda oferece: invalida a agenda junto. */
async function invalidateSchedule() {
  await queryClient.invalidateQueries({ queryKey: key });
  await queryClient.invalidateQueries({ queryKey: qk.sessions() });
}

export function useWorkHours() {
  return useQuery({ queryKey: [...key, "hours"], queryFn: scheduleApi.getHours, ...CACHE.SETTINGS });
}

export function useSetWorkHours() {
  return useMutation({
    mutationFn: (days: WorkDay[]) => scheduleApi.setHours(days),
    onSuccess: invalidateSchedule,
  });
}

export function useScheduleBlocks() {
  return useQuery({ queryKey: [...key, "blocks"], queryFn: scheduleApi.listBlocks, staleTime: 0 });
}

export function useAddBlock() {
  return useMutation({ mutationFn: scheduleApi.addBlock, onSuccess: invalidateSchedule });
}

export function useDeleteBlock() {
  return useMutation({ mutationFn: scheduleApi.deleteBlock, onSuccess: invalidateSchedule });
}
