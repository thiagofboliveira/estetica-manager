import type { AgendaItem } from "./api";

/** O atendimento da reserva já aconteceu? Então cobrar também conclui (RV-01). */
export function isPastAppointment(item: Pick<AgendaItem, "scheduled_at">, now: Date = new Date()): boolean {
  return new Date(item.scheduled_at).getTime() <= now.getTime();
}

/**
 * Link da venda a partir de uma reserva da agenda. Leva cliente, procedimento e a
 * própria reserva; `complete=1` só quando o horário já passou, para a venda também
 * marcar o atendimento como concluído.
 */
export function saleUrlForBooking(item: AgendaItem, now: Date = new Date()): string {
  const params = new URLSearchParams({ booking_id: item.id });
  if (item.patient_id) params.set("patient_id", item.patient_id);
  if (item.patient_name) params.set("patient_name", item.patient_name);
  if (item.procedure_id) params.set("procedure_id", item.procedure_id);
  if (isPastAppointment(item, now)) params.set("complete", "1");
  return `/vendas/nova?${params.toString()}`;
}

export function chargeLabel(item: Pick<AgendaItem, "scheduled_at">, now: Date = new Date()): string {
  return isPastAppointment(item, now) ? "Concluir e cobrar" : "Cobrar agora";
}
