import { api } from "@/lib/http/client";

export type Modality = "IN_PERSON" | "REMOTE";

export type SessionStatus =
  | "PENDING"
  | "SCHEDULED"
  | "CONFIRMED"
  | "COMPLETED"
  | "NO_SHOW"
  | "CANCELLED"
  | "EXPIRED";

export type BookingStatus = "SCHEDULED" | "CONVERTED" | "CANCELLED" | "NO_SHOW";

export type AgendaItem = {
  id: string;
  type: "SESSION" | "BOOKING";
  patient_id: string | null;
  patient_name: string;
  patient_phone: string | null;
  procedure_id?: string | null;
  procedure_name: string;
  /** null = duração padrão da agenda. */
  duration_minutes?: number | null;
  /** Alertas clínicos da anamnese (ex.: "Possui alergia?: Sim"). */
  risk_alerts?: string[];
  /** A cliente já preencheu uma ficha de anamnese (dela ou desta reserva). */
  has_anamnesis?: boolean;
  consent_whatsapp?: boolean;
  /** Mensagem de confirmação (ou lembrete, se já confirmou) para atendimento futuro e ativo. */
  confirmation_message?: string | null;
  scheduled_at: string;
  modality: Modality;
  status: string;
  sequence_number: number | null;
  total_sessions: number | null;
  note: string | null;
  confirmed_at: string | null;
  professional_id?: string | null;
  professional_name?: string | null;
};

export type OpenPackage = {
  sale_id: string;
  sale_item_id: string;
  patient_id: string;
  patient_name: string;
  patient_phone: string | null;
  procedure_id: string;
  procedure_name: string;
  total_sessions: number;
  used_sessions: number;
  pending_sessions: number;
  last_session_completed_at: string | null;
  next_pending_session_id: string | null;
};

export type SessionUpdateInput = {
  scheduled_at?: string | null;
  status?: SessionStatus | null;
  cost_override?: string | null;
  notes?: string | null;
};

export type BookingCreateInput = {
  patient_id?: string | null;
  patient_name_hint?: string | null;
  patient_phone?: string | null;
  procedure_id?: string | null;
  scheduled_at: string;
  modality?: Modality;
  note?: string | null;
};

export type BookingUpdateInput = {
  patient_id?: string | null;
  patient_name_hint?: string | null;
  scheduled_at?: string | null;
  modality?: Modality | null;
  note?: string | null;
  status?: BookingStatus | null;
};

export type FreeSlots = {
  slots: string[];
  message: string;
};

export type UnconfirmedSession = {
  session_id: string;
  type: "SESSION" | "BOOKING";
  patient_name: string;
  patient_phone: string | null;
  procedure_name: string;
  scheduled_at: string;
  modality: Modality;
  whatsapp_link: string;
  consent_whatsapp: boolean;
  confirmed_at: string | null;
  /** PV-01: quem confirmou — a própria paciente pelo link, ou a profissional. */
  confirmed_via?: "PROFESSIONAL" | "PATIENT" | null;
};

export const sessionsApi = {
  /** Sem `to`: todos os atendimentos a partir de `from` (visão "Todos os próximos"). */
  getAgenda: (from: string, to: string | null, options?: { scope?: "me" | "clinic"; professional_id?: string }) => {
    const qs = new URLSearchParams({ from });
    if (to) qs.set("to", to);
    if (options?.scope) qs.set("scope", options.scope);
    if (options?.professional_id) qs.set("professional_id", options.professional_id);
    return api.get<AgendaItem[]>(`/sessions?${qs.toString()}`);
  },
  getOpenPackages: () => api.get<OpenPackage[]>("/packages/open"),
  updateSession: (id: string, payload: SessionUpdateInput) =>
    api.patch<void>(`/sessions/${id}`, payload),
  /** Atendimentos que já passaram e seguem "agendados" (últimos 30 dias). */
  getAwaitingOutcome: () => api.get<AgendaItem[]>("/sessions/awaiting-outcome"),
  /** Mensagem de remarcação (sessão ou reserva) com o link de confirmação do novo horário. */
  getRescheduleMessage: (id: string) =>
    api.get<{ message: string }>(`/sessions/${encodeURIComponent(id)}/reschedule-message`),
  getUnconfirmed: () => api.get<UnconfirmedSession[]>("/sessions/unconfirmed"),
  confirmSession: (id: string) => api.post<void>(`/sessions/${id}/confirm`, {}),
  confirmBooking: (id: string) => api.post<void>(`/bookings/${id}/confirm`, {}),
  /** Roteia automaticamente para o endpoint correto conforme o tipo do item. */
  confirmItem: (item: Pick<UnconfirmedSession, "session_id" | "type">) =>
    item.type === "BOOKING"
      ? api.post<void>(`/bookings/${item.session_id}/confirm`, {})
      : api.post<void>(`/sessions/${item.session_id}/confirm`, {}),
  getFreeSlots: (date: string, procedureId?: string, excludeItemId?: string) => {
    const qs = new URLSearchParams({ date });
    if (procedureId) qs.set("procedure_id", procedureId);
    if (excludeItemId) qs.set("exclude_item_id", excludeItemId);
    return api.get<FreeSlots>(`/free-slots?${qs.toString()}`);
  },
};


export type PendingBooking = {
  id: string;
  patient_name: string | null;
  patient_name_hint: string | null;
  procedure_name: string | null;
  scheduled_at: string;
  created_at: string;
  modality: Modality;
};

export const bookingsApi = {
  listPending: () => api.get<PendingBooking[]>("/bookings/pending"),
  create: (payload: BookingCreateInput) => api.post<void>("/bookings", payload),
  update: (id: string, payload: BookingUpdateInput) =>
    api.patch<void>(`/bookings/${id}`, payload),
};
