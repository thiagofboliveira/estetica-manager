import { describe, expect, it } from "vitest";
import {
  formatAxisCents,
  isSeriesAllZero,
  longMonthLabel,
  monthDateRange,
  shortMonthLabel,
  toChartRows,
} from "./monthlySeries";

const p = (ym: string, g: string, n: string) => ({
  year_month: ym,
  gross_revenue: g,
  net_profit: n,
  sale_count: 0,
});

describe("monthlySeries", () => {
  it("rótulos de mês", () => {
    expect(shortMonthLabel("2026-05")).toBe("mai");
    expect(longMonthLabel("2026-03")).toBe("março de 2026");
  });

  it("intervalo do mês, inclusive fevereiro bissexto", () => {
    expect(monthDateRange("2026-02")).toEqual({ from: "2026-02-01", to: "2026-02-28" });
    expect(monthDateRange("2024-02").to).toBe("2024-02-29");
    expect(monthDateRange("2026-12").to).toBe("2026-12-31");
  });

  it("converte para centavos inteiros sem float", () => {
    const rows = toChartRows([p("2026-05", "1234.56", "0.10"), p("2026-06", "0.00", "0.00")]);
    expect(rows[0].grossCents).toBe(123456);
    expect(rows[0].netCents).toBe(10);
    expect(rows[1].grossCents).toBe(0);
  });

  it("série toda zerada", () => {
    expect(isSeriesAllZero([p("2026-05", "0.00", "0.00")])).toBe(true);
    expect(isSeriesAllZero([p("2026-05", "0.01", "0.00")])).toBe(false);
  });

  it("eixo compacto", () => {
    expect(formatAxisCents(1200000)).toMatch(/12/);
  });
});
