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
  clinic_name?: string | null;
  procedures: PublicProcedure[];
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

export const publicBookingApi = {
  getAgendaInfo: (slug: string) =>
    api.get<PublicProfessionalInfo>(`/public/agenda/${encodeURIComponent(slug)}`),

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
