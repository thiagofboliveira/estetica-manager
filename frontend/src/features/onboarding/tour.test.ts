import { afterEach, describe, expect, it } from "vitest";
import { TOUR_STEPS, cardPlacement, findTarget, setTourStatus, tourStatus } from "./tour";

function el(tour: string, rect: Partial<DOMRect>): HTMLElement {
  const e = document.createElement("a");
  e.setAttribute("data-tour", tour);
  e.getBoundingClientRect = () =>
    ({ top: 0, left: 0, width: 0, height: 0, right: 0, bottom: 0, x: 0, y: 0, toJSON: () => ({}), ...rect }) as DOMRect;
  document.body.appendChild(e);
  return e;
}

afterEach(() => {
  document.body.innerHTML = "";
  localStorage.clear();
});

describe("tour do primeiro acesso", () => {
  it("tem 5 passos e termina na checklist de configuração", () => {
    expect(TOUR_STEPS).toHaveLength(5);
    expect(TOUR_STEPS.at(-1)?.targets).toEqual(["checklist", "checklist-done"]);
  });

  it("usa o destino visível: barra de baixo no celular, não o menu lateral escondido", () => {
    el("agenda", { left: -300, right: -40, width: 260, height: 40 }); // menu lateral fechado (fora da tela)
    const bottom = el("agenda", { left: 80, right: 150, top: 790, width: 70, height: 56 });
    const step = TOUR_STEPS.find((s) => s.id === "agenda")!;
    expect(findTarget(step, document, 390)?.el).toBe(bottom);
  });

  it("Relacionamento no celular cai no botão Mais", () => {
    el("relacionamento", { left: -300, right: -40, width: 260, height: 40 });
    const mais = el("mais", { left: 320, right: 380, top: 790, width: 60, height: 56 });
    const step = TOUR_STEPS.find((s) => s.id === "relacionamento")!;
    expect(findTarget(step, document, 390)).toEqual({ el: mais, key: "mais" });
  });

  it("sem destino visível, o passo aparece sem destaque", () => {
    expect(findTarget(TOUR_STEPS[4], document, 390)).toBeNull();
  });

  it("cartão vai para cima quando o destaque está embaixo (barra do celular)", () => {
    expect(cardPlacement({ top: 790, height: 56 } as DOMRect, 844)).toBe("top");
    expect(cardPlacement({ top: 100, height: 40 } as DOMRect, 844)).toBe("bottom");
    expect(cardPlacement(null, 844)).toBe("bottom");
  });

  it("lembra por usuária se ela já viu ou pulou", () => {
    expect(tourStatus("u1")).toBeNull();
    setTourStatus("u1", "skipped");
    expect(tourStatus("u1")).toBe("skipped");
    expect(tourStatus("u2")).toBeNull();
  });
});
