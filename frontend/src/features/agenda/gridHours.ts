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

/** Passos da grade, em minutos (RA-05). */
export const GRID_STEPS = [15, 30, 60] as const;
export type GridStep = (typeof GRID_STEPS)[number];
export const DEFAULT_GRID_STEP: GridStep = 30;
/** Duração assumida quando o atendimento não declara a sua (igual à janela padrão da agenda). */
export const DEFAULT_APPOINTMENT_MINUTES = 60;

export type GridAppointment = { startMinutes: number; durationMinutes: number | null | undefined };

export type GridRow = {
  /** Minutos desde 00:00 em que a linha começa. */
  minutes: number;
  /** Índices (da lista recebida) dos atendimentos que COMEÇAM nesta linha. */
  starting: number[];
  /** Linha coberta por um atendimento que começou antes: não se agenda aqui. */
  covered: boolean;
};

/**
 * Linhas da grade do dia, de `step` em `step` minutos, entre a primeira e a última hora da grade.
 * Respeita a duração: um atendimento de 90 min às 10:00 cobre as linhas até 11:30, e um de 30 min
 * às 10:00 deixa o 10:30 livre para agendar. Atendimento fora do passo (10:10 numa grade de 30)
 * aparece na linha em que cai, e cobre as linhas seguintes até acabar.
 */
export function gridRows(hours: number[], appointments: GridAppointment[], step: GridStep): GridRow[] {
  if (hours.length === 0) return [];
  const first = hours[0] * 60;
  const last = (hours[hours.length - 1] + 1) * 60;
  const rows: GridRow[] = [];
  for (let t = first; t < last; t += step) {
    const starting: number[] = [];
    let covered = false;
    appointments.forEach((a, i) => {
      const end = a.startMinutes + (a.durationMinutes && a.durationMinutes > 0 ? a.durationMinutes : DEFAULT_APPOINTMENT_MINUTES);
      if (a.startMinutes >= t && a.startMinutes < t + step) starting.push(i);
      else if (a.startMinutes < t && end > t) covered = true;
    });
    rows.push({ minutes: t, starting, covered: covered && starting.length === 0 });
  }
  return rows;
}

/** A linha que começa em `minutes` (e dura `step`) do dia `dateStr` já terminou? */
export function isPastRow(dateStr: string, minutes: number, step: number, now: Date = new Date()): boolean {
  const [y, m, d] = dateStr.split("-").map(Number);
  return new Date(y, m - 1, d, 0, minutes + step, 0, 0).getTime() <= now.getTime();
}

export function formatRowTime(minutes: number): string {
  const pad = (n: number) => n.toString().padStart(2, "0");
  return `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`;
}
