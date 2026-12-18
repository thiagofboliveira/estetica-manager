/**
 * Roteiro do chat guiado da página pública (AST-G1, AST-G2). Puro: dado o
 * perfil público e a ação escolhida, devolve a resposta e os próximos botões.
 * Toda resposta vem do cadastro da profissional; nada é inventado. Onde não há
 * conteúdo, o chat diz que a profissional responde e oferece falar com ela.
 */

import { formatBRL } from "@/lib/money/format";
import { money } from "@/lib/money/money";
import { formatDuration } from "@/lib/format/duration";
import type { PublicFaq, PublicProcedure, PublicProfessionalInfo } from "./api";

export type ChatAction =
  | { type: "menu" }
  | { type: "prices" }
  | { type: "procedure"; id: string }
  | { type: "care_menu" }
  | { type: "care"; id: string }
  | { type: "logistics" }
  | { type: "policy" }
  | { type: "faqs" }
  | { type: "faq"; id: string }
  | { type: "book"; procedureId?: string }
  | { type: "other" }
  | { type: "handoff" };

/** `primary`: a ação principal da resposta (agendar), em destaque. */
export type ChatOption = { label: string; action: ChatAction; primary?: boolean };

export type ChatReply = { text: string; options: ChatOption[] };

/** Nome curto para eventos (`detail`): só [a-z0-9_]. */
export function actionKey(action: ChatAction): string {
  return action.type;
}

const NAME_MAX = 60;

/**
 * Nome curto para o chat. Há procedimentos cadastrados com a descrição inteira
 * no nome ("Drenagem Facial: Técnica de massagem…"), o que vira um botão do
 * tamanho da tela. Usa o trecho antes de ":" ou " — " quando é um título; senão
 * corta em ~60 caracteres numa palavra inteira.
 */
export function shortName(name: string): string {
  // Tira caracteres invisíveis de copia e cola (espaço de largura zero etc.).
  const clean = name.replace(/[\u200B-\u200D\u2060\uFEFF]/g, "").replace(/\s+/g, " ").trim();
  if (clean.length <= NAME_MAX) return clean;
  const title = clean.split(/\s*:\s|\s+—\s+/)[0].trim();
  if (title.length >= 3 && title.length <= NAME_MAX) return title;
  const cut = clean.slice(0, NAME_MAX - 1);
  const space = cut.lastIndexOf(" ");
  const atWord = space > 20 ? cut.slice(0, space) : cut;
  return `${atWord.replace(/[\s,;.:—-]+$/, "")}…`;
}

const BOOK_ANY: ChatOption = { label: "Ver horários e agendar", action: { type: "book" }, primary: true };
const HANDOFF: ChatOption = { label: "Falar com a profissional no WhatsApp", action: { type: "handoff" } };
/**
 * O WhatsApp não é atalho do menu: quem não se encaixa nos assuntos (ou ainda
 * tem dúvida depois de uma resposta) passa pela caixa de dúvida, que registra
 * a pergunta, e só então vê o WhatsApp. Sem isso o chat vira um desvio até o
 * WhatsApp e a profissional continua respondendo tudo na mão.
 */
const NONE: ChatOption = { label: "Nenhuma dessas opções", action: { type: "other" } };
const STILL: ChatOption = { label: "Ainda tenho dúvida", action: { type: "other" } };
const BACK: ChatOption = { label: "Ver outros assuntos", action: { type: "menu" } };

function price(p: PublicProcedure): string {
  return formatBRL(money(p.price));
}

function generalFaqs(info: PublicProfessionalInfo): PublicFaq[] {
  return (info.faqs ?? []).filter((f) => !f.procedure_id);
}

export function menuOptions(info: PublicProfessionalInfo): ChatOption[] {
  const options: ChatOption[] = [];
  if (info.procedures.length > 0) {
    options.push({ label: "Preços e serviços", action: { type: "prices" } });
    options.push({ label: "Preparo e cuidados", action: { type: "care_menu" } });
  }
  if (info.address || info.payment_methods) {
    options.push({ label: "Endereço e pagamento", action: { type: "logistics" } });
  }
  if (info.cancellation_policy) {
    options.push({ label: "Remarcar ou cancelar", action: { type: "policy" } });
  }
  if (generalFaqs(info).length > 0) {
    options.push({ label: "Outras dúvidas", action: { type: "faqs" } });
  }
  if (info.booking_open !== false && info.procedures.length > 0) options.push(BOOK_ANY);
  options.push(NONE);
  return options;
}

export function greeting(info: PublicProfessionalInfo): ChatReply {
  const who = info.clinic_name?.trim() || info.name;
  return {
    text: `Oi! Sou a assistente virtual de ${who}. Como posso te ajudar?`,
    options: menuOptions(info),
  };
}

function procedureOptions(info: PublicProfessionalInfo, kind: "procedure" | "care"): ChatOption[] {
  return info.procedures.map((p) => ({
    label: kind === "procedure" ? `${shortName(p.name)} · ${price(p)}` : shortName(p.name),
    action: { type: kind, id: p.id },
  }));
}

function bookOption(info: PublicProfessionalInfo, procedureId: string): ChatOption[] {
  return info.booking_open !== false
    ? [{ label: "Ver horários e agendar", action: { type: "book", procedureId }, primary: true }]
    : [];
}

export function reply(action: ChatAction, info: PublicProfessionalInfo): ChatReply {
  switch (action.type) {
    case "menu":
      return { text: "Claro! Sobre o que é a sua dúvida?", options: menuOptions(info) };

    case "prices":
      return { text: "Estes são os serviços. Toque em um para ver os detalhes:", options: procedureOptions(info, "procedure") };

    case "procedure": {
      const p = info.procedures.find((x) => x.id === action.id);
      if (!p) return { text: "Não encontrei esse serviço.", options: menuOptions(info) };
      const lines = [`${shortName(p.name)}: ${price(p)}.`];
      if (p.duration_minutes) lines.push(`Duração: ${formatDuration(p.duration_minutes)}.`);
      if (p.session_plan === "MULTIPLE") lines.push("Costuma ser feito em mais de uma sessão.");
      if (p.description?.trim()) lines.push(p.description.trim());
      const hasCare = Boolean(p.preparation?.trim() || p.aftercare?.trim());
      return {
        text: lines.join("\n"),
        options: [
          ...bookOption(info, p.id),
          ...(hasCare ? [{ label: "Preparo e cuidados", action: { type: "care", id: p.id } } as ChatOption] : []),
          ...faqOptionsFor(info, p.id),
          STILL,
          BACK,
        ],
      };
    }

    case "care_menu":
      return { text: "De qual serviço?", options: procedureOptions(info, "care") };

    case "care": {
      const p = info.procedures.find((x) => x.id === action.id);
      if (!p) return { text: "Não encontrei esse serviço.", options: menuOptions(info) };
      const parts: string[] = [];
      if (p.preparation?.trim()) parts.push(`Antes: ${p.preparation.trim()}`);
      if (p.aftercare?.trim()) parts.push(`Depois: ${p.aftercare.trim()}`);
      if (parts.length === 0) {
        return {
          text: `A profissional explica o preparo e os cuidados de ${shortName(p.name)} pessoalmente.`,
          options: [...bookOption(info, p.id), STILL, BACK],
        };
      }
      return { text: `${shortName(p.name)}\n${parts.join("\n")}`, options: [...bookOption(info, p.id), STILL, BACK] };
    }

    case "logistics": {
      const lines: string[] = [];
      if (info.address) lines.push(`Endereço: ${info.address}`);
      if (info.payment_methods) lines.push(`Pagamento: ${info.payment_methods}`);
      return { text: lines.join("\n") || "A profissional passa essas informações pelo WhatsApp.", options: [STILL, BACK] };
    }

    case "policy":
      return {
        text: info.cancellation_policy?.trim() || "A profissional passa a política pelo WhatsApp.",
        options: [STILL, BACK],
      };

    case "faqs":
      return {
        text: "Escolha a sua dúvida:",
        options: [...generalFaqs(info).map((f) => ({ label: f.question, action: { type: "faq", id: f.id } } as ChatOption)), BACK],
      };

    case "faq": {
      const f = (info.faqs ?? []).find((x) => x.id === action.id);
      if (!f) return { text: "Não encontrei essa dúvida.", options: menuOptions(info) };
      return {
        text: f.answer,
        options: [...(f.procedure_id ? bookOption(info, f.procedure_id) : []), STILL, BACK],
      };
    }

    case "other":
      return {
        text: info.whatsapp
          ? "Me conta sua dúvida aqui embaixo que eu aviso a profissional. Se preferir, fale direto com ela no WhatsApp."
          : "Me conta sua dúvida aqui embaixo que eu aviso a profissional.",
        options: [...(info.whatsapp ? [HANDOFF] : []), BACK],
      };

    case "book":
      return { text: "Vou te levar para os horários livres.", options: [] };

    case "handoff":
      return info.whatsapp
        ? { text: "Vou abrir o WhatsApp da profissional com a sua mensagem.", options: [BACK] }
        : {
            text: "Escreva sua dúvida aqui embaixo que eu aviso a profissional.",
            options: [BACK],
          };
  }
}

function faqOptionsFor(info: PublicProfessionalInfo, procedureId: string): ChatOption[] {
  return (info.faqs ?? [])
    .filter((f) => f.procedure_id === procedureId)
    .slice(0, 4)
    .map((f) => ({ label: f.question, action: { type: "faq", id: f.id } }));
}

/** Link do WhatsApp da profissional com a dúvida já escrita. */
export function whatsAppLink(whatsapp: string, clinicOrName: string, question?: string): string {
  const base = `Oi! Vim pela página de agendamento de ${clinicOrName}`;
  const text = question?.trim() ? `${base} e tenho uma dúvida: ${question.trim()}` : `${base} e tenho uma dúvida.`;
  return `https://wa.me/${whatsapp}?text=${encodeURIComponent(text)}`;
}
