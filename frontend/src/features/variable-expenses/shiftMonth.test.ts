import { describe, expect, it } from "vitest";
import { shiftMonth } from "./shiftMonth";

describe("shiftMonth", () => {
  it("vira o ano nos dois sentidos", () => {
    expect(shiftMonth("2026-12", 1)).toBe("2027-01");
    expect(shiftMonth("2026-01", -1)).toBe("2025-12");
    expect(shiftMonth("2026-06", 0)).toBe("2026-06");
    expect(shiftMonth("2026-03", 11)).toBe("2027-02");
  });
});
