import { describe, expect, it } from "vitest";
import { partialRange, wholeDaysRange } from "./blockRange";

describe("blockRange", () => {
  it("dia inteiro vai até o início do dia seguinte (intervalo aberto)", () => {
    const { starts_at, ends_at } = wholeDaysRange("2026-12-25", "2026-12-25");
    expect(new Date(ends_at).getTime() - new Date(starts_at).getTime()).toBe(24 * 60 * 60 * 1000);
  });

  it("vários dias cobrem todos eles", () => {
    const { starts_at, ends_at } = wholeDaysRange("2026-12-24", "2026-12-26");
    expect(new Date(ends_at).getTime() - new Date(starts_at).getTime()).toBe(3 * 24 * 60 * 60 * 1000);
  });

  it("bloqueio parcial respeita o horário", () => {
    const { starts_at, ends_at } = partialRange("2026-12-10", "14:00", "16:00");
    expect(new Date(ends_at).getTime() - new Date(starts_at).getTime()).toBe(2 * 60 * 60 * 1000);
  });
});
