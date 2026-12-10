import { describe, expect, it } from "vitest";
import { formatPercentPoints } from "./format";

describe("formatPercentPoints", () => {
  it("formata pontos percentuais em pt-BR sem float", () => {
    expect(formatPercentPoints("1.9900")).toBe("1,99%");
    expect(formatPercentPoints("3.2000")).toBe("3,20%");
    expect(formatPercentPoints("0.0000")).toBe("0,00%");
    expect(formatPercentPoints("18.75")).toBe("18,75%");
    expect(formatPercentPoints("2.1250")).toBe("2,125%");
    expect(formatPercentPoints("5")).toBe("5,00%");
  });
  it("devolve o texto original se não for número", () => {
    expect(formatPercentPoints("abc")).toBe("abc");
  });
});
