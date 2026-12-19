import { describe, expect, it } from "vitest";
import { accessNotice, formatDeadline } from "./accessNotice";

const base = { is_subscription_active: true, access_until: null, invoice_url: null };

describe("accessNotice", () => {
  it("renovação recusada, ainda com acesso: avisa o prazo e leva à fatura", () => {
    const n = accessNotice(
      {
        display_status: "PAST_DUE",
        is_subscription_active: true,
        access_until: "2027-01-20T15:30:00Z",
        invoice_url: "https://www.asaas.com/i/abc",
      },
      "UTC",
    )!;
    expect(n.kind).toBe("pastDueGrace");
    expect(n.text).toContain("Não conseguimos cobrar a renovação");
    expect(n.text).toContain("20/01 às 15:30");
    expect(n.invoiceUrl).toBe("https://www.asaas.com/i/abc");
  });

  it("renovação recusada sem prazo vindo da API: não inventa data", () => {
    const n = accessNotice({ ...base, display_status: "PAST_DUE" })!;
    expect(n.kind).toBe("pastDueGrace");
    expect(n.text).not.toMatch(/\d{2}\/\d{2}/);
  });

  it("renovação recusada e prazo vencido: diz que o acesso está suspenso", () => {
    const n = accessNotice({ ...base, display_status: "PAST_DUE", is_subscription_active: false })!;
    expect(n.kind).toBe("pastDueBlocked");
    expect(n.cta).toBe("Regularizar");
  });

  it("não aparece como 'degustação encerrada' para quem já pagou um dia", () => {
    const n = accessNotice({ ...base, display_status: "PAST_DUE", is_subscription_active: false })!;
    expect(n.text).not.toContain("degustação");
  });

  it("cancelou mas o período pago vale: sem aviso; terminou: convida a voltar", () => {
    expect(accessNotice({ ...base, display_status: "CANCELED" })).toBeNull();
    const n = accessNotice({ ...base, display_status: "CANCELED", is_subscription_active: false })!;
    expect(n.kind).toBe("canceledEnded");
  });

  it("teste vencido e sem assinatura mantêm o aviso de degustação", () => {
    for (const s of ["TRIAL_EXPIRED", "NONE"]) {
      const n = accessNotice({ ...base, display_status: s, is_subscription_active: false })!;
      expect(n.kind).toBe("trialEnded");
    }
  });

  it("em dia, em teste, passe livre ou sem estado: nada a avisar", () => {
    for (const s of ["ACTIVE", "TRIAL", "FREE_PASS", undefined]) {
      expect(accessNotice({ ...base, display_status: s })).toBeNull();
    }
  });
});

describe("formatDeadline", () => {
  it("formata dia e hora no fuso informado", () => {
    expect(formatDeadline("2027-01-20T02:05:00Z", "America/Sao_Paulo")).toBe("19/01 às 23:05");
  });
});
