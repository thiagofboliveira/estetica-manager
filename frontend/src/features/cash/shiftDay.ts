/** "2026-12-10" + 1 → "2026-12-11", sem passar por fuso (só aritmética de calendário). */
export function shiftDay(iso: string, delta: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const date = new Date(Date.UTC(y, m - 1, d + delta));
  return date.toISOString().slice(0, 10);
}
