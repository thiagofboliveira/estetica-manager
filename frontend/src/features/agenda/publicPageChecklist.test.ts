import { describe, expect, it } from "vitest";
import { publicPageGaps } from "./publicPageChecklist";

const completo = {
  avatar_url: "https://exemplo.com/foto.jpg",
  instagram_handle: "clinica",
  address: "Rua A, 10",
  cancellation_policy: "Avise com 24 horas.",
  reviews_url: "https://g.page/r/abc",
};

describe("publicPageGaps", () => {
  it("página completa não mostra nada", () => {
    expect(publicPageGaps(completo, 5)).toEqual([]);
  });

  it("aponta cada campo vazio ou só com espaços", () => {
    const keys = publicPageGaps({ ...completo, avatar_url: null, cancellation_policy: "  " }, 3).map(
      (g) => g.key,
    );
    expect(keys).toEqual(["photo", "policy"]);
  });

  it("sem serviço é o primeiro item e manda para Procedimentos", () => {
    const [first] = publicPageGaps(completo, 0);
    expect(first.key).toBe("services");
    expect(first.where).toBe("procedures");
  });

  it("não acusa falta de serviço enquanto a lista não carregou", () => {
    expect(publicPageGaps(completo, null)).toEqual([]);
  });
});
