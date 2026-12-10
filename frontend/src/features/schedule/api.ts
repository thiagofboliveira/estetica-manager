import { api } from "@/lib/http/client";

export type WorkDay = {
  weekday: number; // 0 = segunda ... 6 = domingo
  is_open: boolean;
  start_time: string; // "HH:MM:SS"
  end_time: string;
  break_start: string | null;
  break_end: string | null;
};

export type WorkHours = {
  /** false = ainda não configurado: vale a janela padrão da agenda em todos os dias. */
  configured: boolean;
  days: WorkDay[];
};

export type ScheduleBlock = {
  id: string;
  starts_at: string;
  ends_at: string;
  reason: string | null;
};

export const scheduleApi = {
  getHours: () => api.get<WorkHours>("/schedule/hours"),
  setHours: (days: WorkDay[]) => api.put<WorkHours>("/schedule/hours", { days }),
  listBlocks: () => api.get<ScheduleBlock[]>("/schedule/blocks"),
  addBlock: (payload: { starts_at: string; ends_at: string; reason: string | null }) =>
    api.post<ScheduleBlock>("/schedule/blocks", payload),
  deleteBlock: (id: string) => api.del<void>(`/schedule/blocks/${id}`),
};
