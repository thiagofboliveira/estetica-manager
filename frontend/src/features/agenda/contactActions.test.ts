import { describe, expect, it } from "vitest";
import type { AgendaItem } from "./api";
import { anamnesisAction, anamnesisInviteMessage, confirmationAction } from "./contactActions";

const base: AgendaItem = {
  id: "s1",
  type: "SESSION",
  patient_id: "p1",
  patient_name: "Erica de Araújo",
  patient_phone: "87988130231",
  procedure_name: "Limpeza",
  scheduled_at: "2026-12-17T13:00:00Z",
  modality: "IN_PERSON",
  status: "SCHEDULED",
  sequence_number: null,
  total_sessions: null,
  note: null,
  confirmed_at: null,
  consent_whatsapp: true,
  confirmation_message: "Oi Erica! Confirme por aqui: https://x/confirmar/t",
};

describe("confirmationAction", () => {
  it("com consentimento e telefone abre o WhatsApp", () => {
    const a = confirmationAction(base);
    expect(a?.kind).toBe("whatsapp");
    expect(a?.label).toBe("Pedir confirmação");
    if (a?.kind === "whatsapp") expect(a.url).toContain("wa.me/5587988130231");
  });
  it("sem consentimento ou sem telefone, copia a mensagem", () => {
    expect(confirmationAction({ ...base, consent_whatsapp: false })?.kind).toBe("copy");
    expect(confirmationAction({ ...base, patient_phone: null })?.kind).toBe("copy");
  });
  it("quem já confirmou recebe lembrete", () => {
    expect(confirmationAction({ ...base, confirmed_at: "2026-12-12T10:00:00Z" })?.label).toBe("Enviar lembrete");
  });
  it("sem mensagem (passado, concluído) não mostra o botão", () => {
    expect(confirmationAction({ ...base, confirmation_message: null })).toBeNull();
  });
});

describe("anamnesisAction", () => {
  it("ficha preenchida leva à aba de anamnese da cliente", () => {
    expect(anamnesisAction({ ...base, has_anamnesis: true })).toEqual({
      kind: "view",
      to: "/pacientes/p1?aba=anamnese",
    });
  });
  it("sem ficha oferece preencher", () => {
    expect(anamnesisAction(base)).toEqual({ kind: "fill" });
    // Preenchida numa reserva sem cadastro: não diz que falta; abre a lista de fichas.
    expect(anamnesisAction({ ...base, has_anamnesis: true, patient_id: null })).toEqual({
      kind: "view",
      to: "/anamnese?aba=fichas",
    });
  });
  it("convite usa só o primeiro nome", () => {
    expect(anamnesisInviteMessage("Erica de Araújo", "https://x/anamnese/t")).toMatch(/^Oi Erica! .*https:\/\/x\/anamnese\/t/);
  });
});
