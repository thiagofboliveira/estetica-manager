import { describe, expect, it } from "vitest";
import {
  actionResult,
  describeAction,
  describeImpersonation,
  riskLabel,
  statusLabel,
  trialLabel,
  type ImpersonationAction,
} from "./saasMetrics";

describe("saasMetrics labels", () => {
  it("traduz status e risco, e devolve o código desconhecido sem inventar", () => {
    expect(statusLabel("FREE_PASS")).toBe("Passe livre");
    expect(statusLabel("PAST_DUE")).toBe("Inadimplente");
    expect(statusLabel("TRIAL_EXPIRED")).toBe("Teste vencido");
    expect(statusLabel("OUTRO")).toBe("OUTRO");
    expect(statusLabel(null)).toBe("—");
    expect(riskLabel("NO_RECENT_ACTIVITY")).toContain("14 dias");
  });

  it("formata dias restantes de teste", () => {
    expect(trialLabel(null)).toBe("—");
    expect(trialLabel(1)).toBe("1 dia");
    expect(trialLabel(12)).toBe("12 dias");
  });
});

describe("log de auditoria em linguagem comum", () => {
  const base: ImpersonationAction = {
    id: "1",
    actor_id: "a",
    actor_name: "Thiago Oliveira",
    target_id: "b",
    target_name: "Fabiana Souza",
    method: "PATCH",
    path: "/api/v1/users/me/public-profile",
    status_code: 200,
    created_at: "2026-12-17T10:00:00Z",
  };

  it("monta a frase com primeiros nomes, sem id nem rota", () => {
    const text = describeImpersonation(base);
    expect(text).toBe("Thiago, como Fabiana, editou o perfil público");
    expect(text).not.toContain("/");
    expect(text).not.toContain("PATCH");
  });

  it("descreve ações conhecidas e cai numa regra genérica pelo resto", () => {
    expect(describeAction("POST", "/api/v1/patients")).toBe("cadastrou uma paciente");
    expect(describeAction("DELETE", "/api/v1/sales/123")).toBe("apagou uma venda");
    expect(describeAction("PATCH", "/api/v1/procedures/9")).toBe("editou um procedimento");
    expect(describeAction("POST", "/api/v1/bookings/9/cancel")).toBe("alterou um agendamento");
    expect(describeAction("POST", "/api/v1/coisa-nova")).toBe("fez uma alteração");
  });

  it("não quebra sem nome (conta apagada)", () => {
    expect(describeImpersonation({ ...base, actor_name: null, target_name: null })).toBe(
      "Alguém da plataforma, como uma conta apagada, editou o perfil público",
    );
  });

  it("traduz o resultado em palavras", () => {
    expect(actionResult(201)).toBe("Feito");
    expect(actionResult(422)).toBe("Recusado");
    expect(actionResult(500)).toBe("Falhou");
  });
});
