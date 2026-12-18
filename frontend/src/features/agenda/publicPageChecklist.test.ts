import { describe, expect, it } from "vitest";
import { publicPageGaps } from "./publicPageChecklist";

const completo = {
  avatar_url: "https://exemplo.com/foto.jpg",
  instagram_handle: "clinica",
  address: "Rua A, 10",
  cancellation_policy: "Avise com 24 horas.",
  reviews_url: "https://g.page/r/abc",
  payment_methods: "Pix e cartão",
  phone: "+5531987654321",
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

  it("aponta WhatsApp e formas de pagamento, que o chat usa", () => {
    const keys = publicPageGaps({ ...completo, phone: null, payment_methods: " " }, 3).map((g) => g.key);
    expect(keys).toEqual(["whatsapp", "payment"]);
  });

  it("conta serviços sem conteúdo para o chat e manda para Procedimentos", () => {
    const gap = publicPageGaps(completo, 3, 2).find((g) => g.key === "content");
    expect(gap?.label).toBe("2 serviços sem explicação ou cuidados para o chat responder");
    expect(gap?.where).toBe("procedures");
    expect(publicPageGaps(completo, 3, 0)).toEqual([]);
  });
});
