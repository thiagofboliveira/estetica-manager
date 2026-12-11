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
  if (item.procedure_id) params.set("procedure_id", item.procedure_id);
  if (isPastAppointment(item, now)) params.set("complete", "1");
  return `/vendas/nova?${params.toString()}`;
}

/**
 * O nome da cliente vai no `state` da navegação, NÃO na URL: o endereço fica no histórico do
 * navegador e nos logs de acesso, e nome de paciente é dado pessoal (N7 da revisão de 11/12).
 * Só serve quando a reserva não tem cadastro (sem patient_id) para achar a cliente pelo nome.
 */
export function saleNavStateForBooking(item: AgendaItem): { patientName?: string } | undefined {
  return !item.patient_id && item.patient_name ? { patientName: item.patient_name } : undefined;
}

export function chargeLabel(item: Pick<AgendaItem, "scheduled_at">, now: Date = new Date()): string {
  return isPastAppointment(item, now) ? "Concluir e cobrar" : "Cobrar agora";
}
