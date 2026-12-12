import { describe, expect, it } from "vitest";
import { formatTimelineDate, isUpcoming, isWarning } from "./timelineFormat";
import type { TimelineEvent } from "./timelineApi";

const base: TimelineEvent = {
  type: "SALE",
  occurred_at: "2026-05-10T17:30:00Z",
  title: "Venda: Peeling",
  detail: null,
  amount: null,
  status: "ACTIVE",
  ref_id: "1",
};

describe("timelineFormat", () => {
  it("formata em pt-BR com dia/mês/ano e hora", () => {
    expect(formatTimelineDate(base.occurred_at)).toMatch(/^10\/05\/2026 \d{2}:\d{2}$/);
  });

  it("marca como atenção cancelamento, estorno, falta e alerta de risco", () => {
    expect(isWarning({ ...base, status: "REFUNDED" })).toBe(true);
    expect(isWarning({ ...base, status: "CANCELLED" })).toBe(true);
    expect(isWarning({ ...base, status: "ACTIVE" })).toBe(false);
    expect(isWarning({ ...base, type: "SESSION", status: "NO_SHOW" })).toBe(true);
    expect(isWarning({ ...base, type: "SESSION", status: "COMPLETED" })).toBe(false);
    expect(isWarning({ ...base, type: "ANAMNESIS", status: "RISK_ALERT" })).toBe(true);
    expect(isWarning({ ...base, type: "ANAMNESIS", status: "OK" })).toBe(false);
  });

  it("reconhece evento futuro", () => {
    const now = new Date("2026-05-10T00:00:00Z");
    expect(isUpcoming(base, now)).toBe(true);
    expect(isUpcoming({ ...base, occurred_at: "2026-05-09T00:00:00Z" }, now)).toBe(false);
  });
});
