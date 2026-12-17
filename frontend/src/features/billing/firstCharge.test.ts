import { describe, expect, it } from "vitest";
import { firstChargeInfo, freeDaysPhrase } from "./firstCharge";
import { TRIAL_DAYS } from "./trial";

const NOW = new Date("2026-12-17T22:00:00Z");

describe("firstChargeInfo", () => {
  it("visitante: teste inteiro, primeira cobrança no fim dele", () => {
    const info = firstChargeInfo(false, undefined, NOW)!;
    expect(info.trialRunning).toBe(true);
    expect(info.daysLeft).toBe(TRIAL_DAYS);
    expect(info.firstCharge.toISOString().slice(0, 10)).toBe("2027-01-16");
  });

  it("logada sem status (carregando ou erro): não inventa data", () => {
    expect(firstChargeInfo(true, undefined, NOW)).toBeNull();
  });

  it("em teste: usa o fim real do teste e os dias que restam", () => {
    const info = firstChargeInfo(
      true,
      { trial_ends_at: "2026-12-22T15:00:00Z", days_left_in_trial: 4 },
      NOW,
    )!;
    expect(info).toMatchObject({ trialRunning: true, daysLeft: 4 });
    expect(info.firstCharge.toISOString().slice(0, 10)).toBe("2026-12-22");
  });

  it("teste encerrado: vence amanhã (UTC), como no backend", () => {
    const info = firstChargeInfo(
      true,
      { trial_ends_at: "2026-12-01T00:00:00Z", days_left_in_trial: 0 },
      NOW,
    )!;
    expect(info.trialRunning).toBe(false);
    expect(info.firstCharge.toISOString().slice(0, 10)).toBe("2026-12-18");
  });
});

describe("freeDaysPhrase", () => {
  it("fala o número real de dias, nunca os 30 fixos", () => {
    expect(freeDaysPhrase(5)).toBe("5 dias grátis");
    expect(freeDaysPhrase(1)).toBe("1 dia grátis");
    expect(freeDaysPhrase(0)).toBe("último dia grátis");
  });
});
