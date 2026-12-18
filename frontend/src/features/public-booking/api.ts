import { api } from "@/lib/http/client";

export type PublicProcedure = {
  id: string;
  name: string;
  price: string;
  return_interval_days: number | null;
  /** null = a clínica usa o horário padrão da agenda. */
  duration_minutes?: number | null;
  session_plan: string;
  image_url?: string | null;
  /** Conteúdo do assistente (AST-C1); null = a profissional não cadastrou. */
  description?: string | null;
  preparation?: string | null;
  aftercare?: string | null;
};

export type PublicFaq = {
  id: string;
  question: string;
  answer: string;
  /** null = dúvida geral da clínica. */
  procedure_id?: string | null;
};

export type PublicProfessionalInfo = {
  name: string;
  slug: string;
  bio: string | null;
  avatar_url?: string | null;
  specialty?: string | null;
  practicing_since?: number | null;
  credentials?: string | null;
  service_area?: string | null;
  reviews_url?: string | null;
  instagram_handle?: string | null;
  address?: string | null;
  /** Texto livre da profissional; null = a seção não aparece. */
  cancellation_policy?: string | null;
  payment_methods?: string | null;
  /** WhatsApp da profissional, só dígitos (wa.me). */
  whatsapp?: string | null;
  clinic_name?: string | null;
  procedures: PublicProcedure[];
  faqs?: PublicFaq[];
  /** false enquanto a profissional não salvou o horário: a página não oferece horários. */
  booking_open?: boolean;
};

export type PublicBookingCreateInput = {
  procedure_id: string;
  scheduled_at: string;
  patient_name: string;
  patient_phone: string;
  note?: string | null;
  patient_consent_whatsapp?: boolean;
};

export type PublicBookingRescheduleInput = {
  scheduled_at?: string;
  procedure_id?: string;
  note?: string | null;
};

export type PublicBooking = {
  id: string;
  professional_name: string;
  professional_slug: string | null;
  patient_name: string;
  patient_phone: string | null;
  procedure_id: string | null;
  procedure_name: string | null;
  procedure_price: string | null;
  /** null = a clínica usa o horário padrão da agenda. */
  duration_minutes?: number | null;
  scheduled_at: string;
  status: "SCHEDULED" | "COMPLETED" | "CANCELLED" | "NO_SHOW";
  note: string | null;
  management_token: string;
};

function tokenHeader(token: string): Record<string, string> {
  return { "X-Booking-Token": token };
}

/** Resposta da IA: texto puro; as ações (agendar) são decididas pelo backend. */
export type PublicAiAnswer = { text: string; procedure_id: string | null; can_book: boolean };
export type PublicQuestionResult = { ok: boolean; answer: PublicAiAnswer | null };

export const publicBookingApi = {
  getAgendaInfo: (slug: string) =>
    api.get<PublicProfessionalInfo>(`/public/agenda/${encodeURIComponent(slug)}`),

  /** Dúvida escrita no chat (AST-G3). O backend mascara telefone, CPF e e-mail. */
  /** Com a IA ligada na clínica (DEC-08), pode voltar a resposta; senão `answer` é null. */
  sendQuestion: (slug: string, text: string, origin: string | null) =>
    api.post<PublicQuestionResult>(`/public/agenda/${encodeURIComponent(slug)}/assistant/questions`, {
      text,
      origin,
    }),

  /** Telemetria do chat (AST-M1). Melhor esforço: falha não atrapalha a paciente. */
  trackChatEvent: (
    slug: string,
    event: { name: string; origin: string | null; detail?: string; procedure_id?: string },
  ) =>
    api
      .post<void>(`/public/agenda/${encodeURIComponent(slug)}/assistant/events`, event)
      .catch(() => undefined),

  getSlots: (slug: string, date: string, procedureId?: string) => {
    const qs = new URLSearchParams({ date });
    if (procedureId) qs.set("procedure_id", procedureId);
    return api.get<string[]>(`/public/agenda/${encodeURIComponent(slug)}/slots?${qs.toString()}`);
  },

  createBooking: (slug: string, payload: PublicBookingCreateInput) =>
    api.post<PublicBooking>(`/public/agenda/${encodeURIComponent(slug)}/bookings`, payload),

  // REV-06: o token vai no header (query string vaza em log de acesso e Referer).
  getBooking: (id: string, token: string) =>
    api.get<PublicBooking>(`/public/bookings/${id}`, { headers: tokenHeader(token) }),

  rescheduleBooking: (id: string, token: string, payload: PublicBookingRescheduleInput) =>
    api.patch<PublicBooking>(`/public/bookings/${id}/reschedule`, payload, {
      headers: tokenHeader(token),
    }),

  cancelBooking: (id: string, token: string) =>
    api.post<PublicBooking>(`/public/bookings/${id}/cancel`, {}, {
      headers: tokenHeader(token),
    }),
};
