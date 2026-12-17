import { describe, expect, it } from "vitest";
import { riskLabel, statusLabel, trialLabel } from "./saasMetrics";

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
