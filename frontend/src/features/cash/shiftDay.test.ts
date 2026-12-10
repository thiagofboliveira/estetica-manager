import { describe, expect, it } from "vitest";
import { shiftDay } from "./shiftDay";

describe("shiftDay", () => {
  it("anda dias de calendário, inclusive virando mês e ano", () => {
    expect(shiftDay("2026-12-10", 1)).toBe("2026-12-11");
    expect(shiftDay("2026-12-31", 1)).toBe("2027-01-01");
    expect(shiftDay("2026-03-01", -1)).toBe("2026-02-28");
    expect(shiftDay("2024-03-01", -1)).toBe("2024-02-29");
  });
});
