import { describe, expect, it } from "vitest";
import { linkWithOrigin, parseOrigin, questionDraftFrom, whatsAppMessages } from "./messages";

describe("linkWithOrigin", () => {
  it("acrescenta a origem com ? ou &", () => {
    expect(linkWithOrigin("https://x.com/agendar/dra", "whatsapp")).toBe("https://x.com/agendar/dra?origem=whatsapp");
    expect(linkWithOrigin("https://x.com/agendar/dra?a=1", "instagram")).toBe(
      "https://x.com/agendar/dra?a=1&origem=instagram",
    );
  });
});

describe("parseOrigin", () => {
  it("aceita só a lista fixa, sem diferenciar maiúsculas", () => {
    expect(parseOrigin("WhatsApp")).toBe("whatsapp");
    expect(parseOrigin("<script>")).toBeNull();
    expect(parseOrigin(null)).toBeNull();
  });
});

describe("whatsAppMessages", () => {
  it("as três mensagens levam o link marcado com origem whatsapp", () => {
    const m = whatsAppMessages("https://x.com/agendar/dra", "Clínica Bela");
    for (const text of [m.greeting, m.away, m.quickReply]) {
      expect(text).toContain("https://x.com/agendar/dra?origem=whatsapp");
    }
    expect(m.greeting).toContain("Clínica Bela");
  });

  it("sem nome de clínica usa um texto neutro", () => {
    expect(whatsAppMessages("https://x.com/a", "  ").greeting).toContain("nossa clínica");
  });
});

describe("questionDraftFrom", () => {
  it("tira os marcadores de dado pessoal do rascunho", () => {
    expect(questionDraftFrom("Posso fazer grávida? meu zap [telefone]")).toBe("Posso fazer grávida? meu zap");
    expect(questionDraftFrom("CPF [CPF] e email [e-mail] ok")).toBe("CPF e email ok");
  });
});
