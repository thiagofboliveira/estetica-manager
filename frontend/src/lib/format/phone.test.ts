import { describe, expect, it } from "vitest";
import { formatPhoneBR } from "./phone";

describe("formatPhoneBR", () => {
  it("formata celular e fixo, com ou sem DDI e pontuação", () => {
    expect(formatPhoneBR("+5587988130231")).toBe("+55 87 98813-0231");
    expect(formatPhoneBR("87988130231")).toBe("+55 87 98813-0231");
    expect(formatPhoneBR("(87) 98813-0231")).toBe("+55 87 98813-0231");
    expect(formatPhoneBR("558733211234")).toBe("+55 87 3321-1234");
  });

  it("devolve como veio o que não reconhece, em vez de inventar máscara", () => {
    expect(formatPhoneBR("12345")).toBe("12345");
    expect(formatPhoneBR("+1 415 555 2671")).toBe("+1 415 555 2671");
  });

  it("vazio fica vazio", () => {
    expect(formatPhoneBR(null)).toBe("");
    expect(formatPhoneBR("")).toBe("");
  });
});
