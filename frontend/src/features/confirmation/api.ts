import { api } from "@/lib/http/client";

/** PV-01: a paciente confirma a presença pelo link do lembrete, sem login. */
export type PresenceState = "PENDING" | "CONFIRMED" | "UNAVAILABLE";

export type Presence = {
  professional_name: string;
  professional_phone: string | null;
  timezone: string;
  patient_first_name: string;
  procedure_name: string;
  scheduled_at: string | null;
  state: PresenceState;
  booking_id: string | null;
  booking_token: string | null;
};

const path = (token: string) => `/public/confirmations/${encodeURIComponent(token)}`;

export const confirmationApi = {
  get: (token: string) => api.get<Presence>(path(token)),
  confirm: (token: string) => api.post<Presence>(path(token), {}),
};
