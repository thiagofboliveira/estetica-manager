import { describe, expect, it } from "vitest";
import { couponDurationNote } from "./couponDuration";

describe("couponDurationNote", () => {
  it("cupom permanente: nada a avisar", () => {
    expect(couponDurationNote({ duration_charges: null, original_amount: "80.00" })).toBeNull();
    expect(couponDurationNote({ original_amount: "80.00" })).toBeNull();
  });

  it("só a primeira cobrança", () => {
    const note = couponDurationNote({ duration_charges: 1, original_amount: "80.00" })!;
    expect(note).toContain("só na 1ª cobrança");
    expect(note).toMatch(/volta a R\$\s80,00/);
  });

  it("várias cobranças", () => {
    const note = couponDurationNote({ duration_charges: 3, original_amount: "195.00" })!;
    expect(note).toContain("nas 3 primeiras cobranças");
    expect(note).toMatch(/R\$\s195,00/);
  });
});
