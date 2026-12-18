/**
 * Textos prontos para levar a paciente ao chat do link (AST-W1, AST-W2).
 * Puro: sem I/O. Quem chama monta o link público (window.location.origin).
 */

export type AssistantOrigin = "whatsapp" | "instagram" | "google" | "site" | "outro";

export const ORIGINS: readonly AssistantOrigin[] = ["whatsapp", "instagram", "google", "site", "outro"];

/** Link do chat com a origem marcada, para medir de onde a paciente veio. */
export function linkWithOrigin(publicUrl: string, origin: AssistantOrigin): string {
  const sep = publicUrl.includes("?") ? "&" : "?";
  return `${publicUrl}${sep}origem=${origin}`;
}

/** Origem válida lida da URL da página pública; qualquer outra coisa vira null. */
export function parseOrigin(raw: string | null | undefined): AssistantOrigin | null {
  const v = (raw ?? "").trim().toLowerCase();
  return (ORIGINS as readonly string[]).includes(v) ? (v as AssistantOrigin) : null;
}

export type WhatsAppMessages = {
  greeting: string;
  away: string;
  quickReply: string;
};

export function whatsAppMessages(publicUrl: string, clinicName: string): WhatsAppMessages {
  const link = linkWithOrigin(publicUrl, "whatsapp");
  const name = clinicName.trim() || "nossa clínica";
  return {
    greeting:
      `Oi! Que bom ter você aqui na ${name} 💚\n` +
      `Para ver preços, cuidados e horários livres, e agendar na hora, é só tocar no link:\n${link}\n` +
      `Se preferir, me escreva aqui que eu respondo assim que puder.`,
    away:
      `Oi! Agora estou fora do horário de atendimento.\n` +
      `Mas você já pode tirar dúvidas e escolher seu horário por aqui:\n${link}\n` +
      `Amanhã eu respondo sua mensagem.`,
    quickReply: `Aqui você vê preços, cuidados e horários livres, e já agenda:\n${link}`,
  };
}

export type FaqSuggestion = { question: string; answer: string };

/**
 * Sugestões para a página não começar em branco (AST-C4). A resposta é um
 * rascunho: a profissional edita antes de salvar.
 */
export const FAQ_SUGGESTIONS: readonly FaqSuggestion[] = [
  { question: "Quais formas de pagamento vocês aceitam?", answer: "Aceitamos Pix, cartão de crédito e débito." },
  { question: "Precisa pagar sinal para agendar?", answer: "Não é preciso sinal. Se não puder vir, avise com antecedência, por favor." },
  { question: "Tem estacionamento?", answer: "Há vagas na rua em frente ao consultório." },
  { question: "Quanto tempo antes devo chegar?", answer: "Chegue 10 minutos antes do horário marcado." },
  { question: "Posso remarcar?", answer: "Pode, sim. Remarque pelo link de agendamento ou me chame no WhatsApp." },
  { question: "Atendem aos sábados?", answer: "Os horários livres aparecem no link de agendamento." },
  { question: "Quantas sessões vou precisar?", answer: "Depende da sua pele: definimos juntas na primeira consulta." },
  { question: "Dói?", answer: "A maioria das pacientes sente só um leve desconforto." },
];

/** Tira os marcadores de dado pessoal ("[telefone]", "[CPF]", "[e-mail]") ao virar rascunho de dúvida. */
export function questionDraftFrom(text: string): string {
  return text
    .replace(/\s*\[(telefone|CPF|e-mail)\]/g, "")
    .replace(/\s{2,}/g, " ")
    .trim()
    .slice(0, 200);
}
