/**
 * Telefone brasileiro para exibição: "+5587988130231" → "+55 87 98813-0231".
 * Só formata o que reconhece (DDD + 8 ou 9 dígitos, com ou sem 55); qualquer outra coisa
 * volta como veio, em vez de inventar uma máscara errada. Usa `normalizeWhatsAppPhone` para
 * a mesma leitura do link do WhatsApp.
 */
import { normalizeWhatsAppPhone } from "@/lib/whatsapp";

export function formatPhoneBR(raw: string | null | undefined): string {
  if (!raw) return "";
  // "+1 415 ..." é de outro país: o normalizador do WhatsApp acrescentaria 55 a qualquer número
  // de 10 ou 11 dígitos e o leria como brasileiro. Um "+" que não seja +55 fica como veio.
  const trimmed = raw.trim();
  if (trimmed.startsWith("+") && !trimmed.startsWith("+55")) return raw;
  const digits = normalizeWhatsAppPhone(raw);
  if (!digits || !digits.startsWith("55") || (digits.length !== 12 && digits.length !== 13)) {
    return raw;
  }
  const local = digits.slice(2); // DDD + número
  const ddd = local.slice(0, 2);
  const number = local.slice(2);
  const split = number.length === 9 ? 5 : 4;
  return `+55 ${ddd} ${number.slice(0, split)}-${number.slice(split)}`;
}
