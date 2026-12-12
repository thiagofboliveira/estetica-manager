import type { TimelineEvent, TimelineEventType } from "./timelineApi";

export const TYPE_LABEL: Record<TimelineEventType, string> = {
  SESSION: "Atendimento",
  SALE: "Venda",
  BOOKING: "Reserva",
  ANAMNESIS: "Anamnese",
  PHOTO: "Foto",
  LOYALTY: "Fidelidade",
};

const DATE_TIME = new Intl.DateTimeFormat("pt-BR", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

/** Instante UTC → data/hora no fuso do aparelho, formato pt-BR ("10/05/2026 14:30"). */
export function formatTimelineDate(iso: string): string {
  return DATE_TIME.format(new Date(iso)).replace(",", "");
}

/** Evento que pede atenção (cancelado, falta, estorno, risco clínico). */
export function isWarning(e: TimelineEvent): boolean {
  if (e.type === "ANAMNESIS") return e.status === "RISK_ALERT";
  if (e.type === "SESSION") return e.status === "NO_SHOW" || e.status === "CANCELLED";
  if (e.type === "SALE") return e.status === "CANCELLED" || e.status === "REFUNDED";
  return false;
}

/** Evento no futuro (agendado/reserva) ainda não aconteceu. */
export function isUpcoming(e: TimelineEvent, now: Date = new Date()): boolean {
  return new Date(e.occurred_at).getTime() > now.getTime();
}
