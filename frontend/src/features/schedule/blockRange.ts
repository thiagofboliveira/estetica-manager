/**
 * Bloqueio de dia(s) inteiro(s): do início do primeiro dia até o início do dia seguinte
 * ao último (intervalo aberto), no fuso do aparelho. Instantes em UTC (I4).
 */
export function wholeDaysRange(fromDate: string, toDate: string): { starts_at: string; ends_at: string } {
  const start = new Date(`${fromDate}T00:00:00`);
  const end = new Date(`${toDate}T00:00:00`);
  end.setDate(end.getDate() + 1);
  return { starts_at: start.toISOString(), ends_at: end.toISOString() };
}

export function partialRange(date: string, from: string, to: string): { starts_at: string; ends_at: string } {
  return {
    starts_at: new Date(`${date}T${from}:00`).toISOString(),
    ends_at: new Date(`${date}T${to}:00`).toISOString(),
  };
}
