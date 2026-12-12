import { describe, expect, it } from "vitest";
import { money } from "@/lib/money/money";
import { buildPayments, EMPTY_SPLIT, splitRemainder, validateSplit, type SplitState } from "./splitPayment";

const total = money("300.00");
const on = (over: Partial<SplitState> = {}): SplitState => ({
  ...EMPTY_SPLIT,
  enabled: true,
  amountA: money("100.00"),
  ...over,
});

describe("splitRemainder", () => {
  it("o resto fecha exato, sem float", () => {
    expect(splitRemainder(total, money("100.00"))).toBe("200.00");
    expect(splitRemainder(money("0.30"), money("0.10"))).toBe("0.20"); // 0.3 - 0.1 em float dá 0.19999...
    expect(splitRemainder(money("1000.10"), money("333.33"))).toBe("666.77");
  });
  it("sem sobra ou sem valor, não há segunda forma", () => {
    expect(splitRemainder(total, money("300.00"))).toBeNull();
    expect(splitRemainder(total, money("300.01"))).toBeNull();
    expect(splitRemainder(total, "")).toBeNull();
    expect(splitRemainder(null, money("10.00"))).toBeNull();
  });
});

describe("validateSplit", () => {
  it("divisão válida não tem erro", () => {
    expect(validateSplit(on(), total)).toBeNull();
  });
  it("pede o procedimento primeiro, o valor, formas diferentes e primeira menor que o total", () => {
    expect(validateSplit(on(), null)).toMatch(/procedimento/);
    expect(validateSplit(on({ amountA: "" }), total)).toMatch(/quanto/);
    expect(validateSplit(on({ amountA: money("0.00") }), total)).toMatch(/quanto/);
    expect(validateSplit(on({ methodA: "CREDIT", methodB: "CREDIT" }), total)).toMatch(/diferentes/);
    expect(validateSplit(on({ amountA: money("300.00") }), total)).toMatch(/menor que o total/);
  });
});

describe("buildPayments", () => {
  it("desligado ou inválido não envia nada", () => {
    expect(buildPayments({ ...on(), enabled: false }, total)).toBeNull();
    expect(buildPayments(on({ amountA: "" }), total)).toBeNull();
  });
  it("monta Pix 100 + crédito 3x com o resto (200)", () => {
    expect(buildPayments(on({ installmentsB: "3" }), total)).toEqual([
      { payment_method: "PIX", installments: 1, amount: "100.00" },
      { payment_method: "CREDIT", installments: 3, amount: "200.00" },
    ]);
  });
  it("parcela só vale no crédito", () => {
    const parts = buildPayments(on({ methodB: "DEBIT", installmentsA: "5", installmentsB: "4" }), total)!;
    expect(parts.map((p) => p.installments)).toEqual([1, 1]);
  });
  it("parcelas inválidas viram 1 e o máximo é 24", () => {
    expect(buildPayments(on({ installmentsB: "abc" }), total)![1].installments).toBe(1);
    expect(buildPayments(on({ installmentsB: "99" }), total)![1].installments).toBe(24);
  });
});
