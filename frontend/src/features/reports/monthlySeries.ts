import { centsToMoney, moneyToCents } from "@/lib/money/parse";
import { money } from "@/lib/money/money";
import { formatBRLCompact } from "@/lib/money/format";
import type { MonthlyPoint } from "@/features/dashboard/api";

const SHORT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const LONG = [
  "janeiro", "fevereiro", "março", "abril", "maio", "junho",
  "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
];

function split(yearMonth: string): { year: number; month: number } {
  const [y, m] = yearMonth.split("-");
  return { year: Number(y), month: Number(m) };
}

/** "2026-05" -> "mai" (eixo; o ano vai no tooltip/tabela). */
export function shortMonthLabel(yearMonth: string): string {
  return SHORT[split(yearMonth).month - 1] ?? yearMonth;
}

/** "2026-05" -> "maio de 2026". */
export function longMonthLabel(yearMonth: string): string {
  const { year, month } = split(yearMonth);
  return `${LONG[month - 1] ?? yearMonth} de ${year}`;
}

/** "2026-02" -> { from: "2026-02-01", to: "2026-02-28" } (sem Date: sem virada de fuso). */
export function monthDateRange(yearMonth: string): { from: string; to: string } {
  const { year, month } = split(yearMonth);
  const leap = (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0;
  const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1];
  const mm = String(month).padStart(2, "0");
  return { from: `${year}-${mm}-01`, to: `${year}-${mm}-${String(days).padStart(2, "0")}` };
}

export type ChartRow = {
  yearMonth: string;
  label: string;
  /** CENTAVOS inteiros — só para a altura da barra; texto sai da string original. */
  grossCents: number;
  netCents: number;
};

export function toChartRows(points: readonly MonthlyPoint[]): ChartRow[] {
  return points.map((p) => ({
    yearMonth: p.year_month,
    label: shortMonthLabel(p.year_month),
    grossCents: moneyToCents(money(p.gross_revenue)),
    netCents: moneyToCents(money(p.net_profit)),
  }));
}

/** Rótulo do eixo Y a partir de centavos: "R$ 12 mil". */
export function formatAxisCents(cents: number): string {
  return formatBRLCompact(centsToMoney(cents));
}

/** true quando todos os meses da janela têm faturamento e lucro zero. */
export function isSeriesAllZero(points: readonly MonthlyPoint[]): boolean {
  return points.every((p) => moneyToCents(money(p.gross_revenue)) === 0 && moneyToCents(money(p.net_profit)) === 0);
}
