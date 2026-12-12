import { toWhatsAppUrl } from "@/lib/whatsapp";
import type { AgendaItem } from "./api";

export type ConfirmationAction =
  | { kind: "whatsapp"; url: string; label: string }
  | { kind: "copy"; message: string; label: string }
  | null;

/**
 * Botão de confirmação do card: abre o WhatsApp só com consentimento e telefone (mesma regra
 * do recibo e dos disparos); sem isso, copia a mensagem. Quem já confirmou recebe lembrete.
 */
export function confirmationAction(item: AgendaItem): ConfirmationAction {
  const message = item.confirmation_message;
  if (!message) return null;
  const label = item.confirmed_at ? "Enviar lembrete" : "Pedir confirmação";
  const url = item.consent_whatsapp ? toWhatsAppUrl(item.patient_phone, message) : null;
  if (url) return { kind: "whatsapp", url, label };
  return { kind: "copy", message, label: item.confirmed_at ? "Copiar lembrete" : "Copiar confirmação" };
}

/** "Ver anamnese" leva à ficha da cliente; sem ficha preenchida, o botão oferece preencher. */
export function anamnesisAction(item: AgendaItem): { kind: "view"; to: string } | { kind: "fill" } {
  if (!item.has_anamnesis) return { kind: "fill" };
  // Reserva sem cadastro: a ficha existe, mas não há página da cliente; abre a lista de fichas.
  if (!item.patient_id) return { kind: "view", to: "/anamnese?aba=fichas" };
  return { kind: "view", to: `/pacientes/${item.patient_id}?aba=anamnese` };
}

export function anamnesisInviteMessage(patientName: string, url: string): string {
  const first = patientName.trim().split(/\s+/)[0] ?? "";
  return `Oi ${first}! 😊 Antes do seu atendimento, preencha sua ficha de anamnese por aqui: ${url} 💜`;
}
