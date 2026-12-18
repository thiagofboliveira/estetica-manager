/**
 * Tour do primeiro acesso: 5 passos pelo que gera valor no primeiro dia, e no
 * fim a checklist de configuração (que é o que faz a profissional agir).
 *
 * Cada passo aponta para um ou mais `data-tour`: o mesmo destino existe na
 * barra lateral (computador) e na barra de baixo (celular); vale o primeiro
 * que estiver visível na tela. Sem nenhum visível, o passo aparece sem destaque.
 */

export type TourStep = {
  id: string;
  title: string;
  text: string;
  /** Valores de data-tour, em ordem de preferência. */
  targets: string[];
  /** Texto conforme o destino achado (ex.: "mais" no celular, checklist já concluída). */
  textByTarget?: Record<string, { title?: string; text: string }>;
};

export const TOUR_STEPS: TourStep[] = [
  {
    id: "inicio",
    title: "Seu dia em uma tela",
    text: "No Início você vê o lucro real do mês e o que precisa resolver hoje: agendamentos novos, atendimentos sem desfecho e retornos.",
    targets: ["inicio"],
  },
  {
    id: "novo",
    title: "Registre cada atendimento",
    text: "Pelo Novo você registra a venda ou agenda um atendimento. É a partir das vendas que o Lumina calcula o seu lucro de verdade.",
    targets: ["novo"],
  },
  {
    id: "agenda",
    title: "Agenda e link de agendamento",
    text: "Na Agenda ficam seus horários, a confirmação pelo WhatsApp e o seu link de agendamento para colocar na bio e no WhatsApp.",
    targets: ["agenda"],
  },
  {
    id: "relacionamento",
    title: "Quem chamar de volta",
    text: "Em Relacionamento o Lumina mostra quais pacientes estão na hora de voltar, com a mensagem pronta para o WhatsApp.",
    targets: ["relacionamento", "mais"],
    textByTarget: {
      mais: {
        text: "No menu Mais, em Relacionamento, o Lumina mostra quais pacientes estão na hora de voltar, com a mensagem pronta para o WhatsApp.",
      },
    },
  },
  {
    id: "configuracao",
    title: "Agora, configure sua clínica",
    text: "Esta lista mostra o que falta: procedimentos, custos e sua página. Com ela completa, os números do Lumina ficam certos.",
    targets: ["checklist", "checklist-done"],
    textByTarget: {
      "checklist-done": {
        title: "Sua clínica já está configurada",
        text: "Você completou a configuração. Agora é registrar cada atendimento pelo Novo para o Lumina mostrar o seu lucro real.",
      },
    },
  },
];

/** O elemento está na tela (não escondido nem fora dela, como o menu lateral fechado). */
export function isOnScreen(el: Element, viewportWidth: number): boolean {
  const r = el.getBoundingClientRect();
  if (r.width <= 0 || r.height <= 0) return false;
  return r.right > 0 && r.left < viewportWidth;
}

/** Primeiro destino visível do passo, e qual data-tour ele é. */
export function findTarget(
  step: TourStep,
  root: ParentNode,
  viewportWidth: number,
): { el: Element; key: string } | null {
  for (const key of step.targets) {
    for (const el of Array.from(root.querySelectorAll(`[data-tour="${key}"]`))) {
      if (isOnScreen(el, viewportWidth)) return { el, key };
    }
  }
  return null;
}

/** Cartão embaixo, a não ser que o destaque esteja na metade de baixo (barra do celular). */
export function cardPlacement(target: DOMRect | null, viewportHeight: number): "top" | "bottom" {
  if (!target) return "bottom";
  return target.top + target.height / 2 > viewportHeight / 2 ? "top" : "bottom";
}

// --- Já viu o tour? (por usuária, neste aparelho) ---------------------------

const key = (userId: string) => `lumina_tour_v1:${userId}`;

export function tourStatus(userId: string): "done" | "skipped" | null {
  try {
    const v = localStorage.getItem(key(userId));
    return v === "done" || v === "skipped" ? v : null;
  } catch {
    return null;
  }
}

export function setTourStatus(userId: string, status: "done" | "skipped"): void {
  try {
    localStorage.setItem(key(userId), status);
  } catch {
    // modo privado: só não lembra
  }
}

/** Abre o tour de qualquer lugar (ex.: "Ver tutorial" no menu). */
export const START_TOUR_EVENT = "lumina:start-tour";
export function requestTour(): void {
  window.dispatchEvent(new Event(START_TOUR_EVENT));
}
