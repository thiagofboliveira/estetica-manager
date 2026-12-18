import { describe, expect, it } from "vitest";
import type { PublicProfessionalInfo } from "./api";
import { formatBRL } from "@/lib/money/format";
import { money } from "@/lib/money/money";
import { greeting, menuOptions, reply, shortName, whatsAppLink } from "./chatFlow";

const info: PublicProfessionalInfo = {
  name: "Dra. Ana",
  slug: "dra-ana",
  bio: null,
  clinic_name: "Clínica Bela",
  address: "Rua A, 10",
  payment_methods: "Pix e cartão",
  cancellation_policy: "Avise com 24 horas.",
  whatsapp: "5531987654321",
  booking_open: true,
  procedures: [
    {
      id: "p1",
      name: "Limpeza de pele",
      price: "250.00",
      return_interval_days: 30,
      duration_minutes: 90,
      session_plan: "SINGLE",
      description: "Limpeza profunda.",
      preparation: "Vir sem maquiagem.",
      aftercare: "Evitar sol por 48h.",
    },
    { id: "p2", name: "Peeling", price: "400.00", return_interval_days: null, session_plan: "MULTIPLE" },
  ],
  faqs: [
    { id: "f1", question: "Tem estacionamento?", answer: "Sim, na rua.", procedure_id: null },
    { id: "f2", question: "Dói?", answer: "Pouco.", procedure_id: "p1" },
  ],
};

const labels = (opts: { label: string }[]) => opts.map((o) => o.label);

describe("chat guiado", () => {
  it("saudação usa o nome da clínica e oferece só o que tem conteúdo", () => {
    const g = greeting(info);
    expect(g.text).toContain("Clínica Bela");
    expect(labels(g.options)).toEqual([
      "Preços e serviços",
      "Preparo e cuidados",
      "Endereço e pagamento",
      "Remarcar ou cancelar",
      "Outras dúvidas",
      "Ver horários e agendar",
      "Nenhuma dessas opções",
    ]);
  });

  it("sem endereço, pagamento, política e dúvidas, o menu encolhe", () => {
    const bare = { ...info, address: null, payment_methods: null, cancellation_policy: null, faqs: [] };
    expect(labels(menuOptions(bare))).toEqual([
      "Preços e serviços",
      "Preparo e cuidados",
      "Ver horários e agendar",
      "Nenhuma dessas opções",
    ]);
  });

  it("detalhe do serviço mostra preço do cadastro, duração e leva ao agendamento", () => {
    const r = reply({ type: "procedure", id: "p1" }, info);
    expect(r.text).toContain(formatBRL(money("250.00")));
    expect(r.text).toContain("Limpeza profunda.");
    expect(r.options[0]).toEqual({
      label: "Ver horários e agendar",
      action: { type: "book", procedureId: "p1" },
      primary: true,
    });
    expect(labels(r.options)).toContain("Dói?");
  });

  it("serviço sem preparo e cuidados não inventa e oferece a caixa de dúvida", () => {
    const r = reply({ type: "care", id: "p2" }, info);
    expect(r.text).toBe("A profissional explica o preparo e os cuidados de Peeling pessoalmente.");
    expect(labels(r.options)).toContain("Ainda tenho dúvida");
  });

  it("o WhatsApp não é atalho do menu: aparece depois de \"Nenhuma dessas opções\"", () => {
    expect(labels(menuOptions(info)).some((l) => l.includes("WhatsApp"))).toBe(false);
    const r = reply({ type: "other" }, info);
    expect(r.text).toContain("Me conta sua dúvida");
    expect(labels(r.options)).toContain("Falar com a profissional no WhatsApp");
    expect(labels(reply({ type: "other" }, { ...info, whatsapp: null }).options).some((l) => l.includes("WhatsApp"))).toBe(false);
  });

  it("toda resposta oferece \"Ainda tenho dúvida\" e nenhuma oferece o WhatsApp direto", () => {
    const answers = [
      reply({ type: "procedure", id: "p1" }, info),
      reply({ type: "care", id: "p1" }, info),
      reply({ type: "logistics" }, info),
      reply({ type: "policy" }, info),
    ];
    for (const r of answers) {
      expect(labels(r.options)).toContain("Ainda tenho dúvida");
      expect(labels(r.options).some((l) => l.includes("WhatsApp"))).toBe(false);
    }
  });

  it("agenda fechada não oferece agendar", () => {
    const closed = { ...info, booking_open: false };
    expect(labels(reply({ type: "procedure", id: "p1" }, closed).options)).not.toContain("Ver horários e agendar");
    expect(labels(menuOptions(closed))).not.toContain("Ver horários e agendar");
  });

  it("sem WhatsApp, falar com a profissional pede a dúvida por escrito", () => {
    expect(reply({ type: "handoff" }, { ...info, whatsapp: null }).text).toContain("Escreva sua dúvida");
  });

  it("link do WhatsApp leva a dúvida escrita", () => {
    const url = whatsAppLink("5531987654321", "Clínica Bela", "Faz em gestante?");
    expect(url.startsWith("https://wa.me/5531987654321?text=")).toBe(true);
    expect(decodeURIComponent(url.split("text=")[1])).toContain("tenho uma dúvida: Faz em gestante?");
  });

  it("encurta nome de procedimento com a descrição colada no nome", () => {
    expect(
      shortName("Drenagem Facial: Técnica de massagem suave, delicada e precisa que estimula o sistema linfático do rosto"),
    ).toBe("Drenagem Facial");
    expect(shortName("Tratamento de Acne — Sessão")).toBe("Tratamento de Acne — Sessão");
    expect(
      shortName(
        "A limpeza de pele é indicada para todos os tipos de pele — oleosa, mista, seca, normal e até sensível — desde que o protocolo seja adaptado",
      ),
    ).toBe("A limpeza de pele é indicada para todos os tipos de pele");
    // Sem separador: corta numa palavra inteira, com reticências.
    const cut = shortName("MELASMA é uma condição crônica e benigna da pele que causa manchas escuras no rosto e precisa de cuidado contínuo");
    expect(cut.length).toBeLessThanOrEqual(60);
    expect(cut.endsWith("…")).toBe(true);
    expect(cut.startsWith("MELASMA é uma condição")).toBe(true);
  });

  it("tira caracteres invisíveis do nome", () => {
    expect(shortName("\u200bMELASMA")).toBe("MELASMA");
    expect(shortName("Endermologia \u200b")).toBe("Endermologia");
  });
});
