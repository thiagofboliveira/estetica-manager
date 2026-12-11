export const DEFAULT_GRID_HOURS = [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20];

type DayHours = { is_open: boolean; start_time: string; end_time: string };

const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);

/**
 * Linhas (horas cheias) da grade do dia, a partir do expediente configurado.
 * 08:00–18:00 → 8..17 (a hora das 18h não começa dentro do expediente). Toda hora que já tem
 * atendimento entra também: a grade nunca esconde um compromisso. Sem expediente, usa o padrão.
 */
export function gridHours(days: DayHours[] | undefined, occupiedHours: number[] = []): number[] {
  const open = (days ?? []).filter((d) => d.is_open);
  let lo: number;
  let hi: number;
  if (open.length === 0) {
    lo = DEFAULT_GRID_HOURS[0];
    hi = DEFAULT_GRID_HOURS[DEFAULT_GRID_HOURS.length - 1];
  } else {
    lo = Math.min(...open.map((d) => Number(d.start_time.slice(0, 2))));
    hi = Math.max(
      ...open.map((d) => {
        const [h, m] = d.end_time.split(":").map(Number);
        return m > 0 ? h : h - 1; // 18:00 termina antes da linha das 18h; 18:30 ainda a usa
      }),
    );
  }
  for (const h of occupiedHours) {
    lo = Math.min(lo, h);
    hi = Math.max(hi, h);
  }
  return range(lo, hi);
}

/** O horário (hora cheia) do dia `dateStr` já passou? Dia passado inteiro também. */
export function isPastSlot(dateStr: string, hour: number, now: Date = new Date()): boolean {
  const [y, m, d] = dateStr.split("-").map(Number);
  return new Date(y, m - 1, d, hour, 59, 59, 999).getTime() < now.getTime();
}
