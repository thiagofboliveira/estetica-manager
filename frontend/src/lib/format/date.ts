/**
 * Formata um objeto Date para o formato aceito por input[type="datetime-local"] (YYYY-MM-DDTHH:mm)
 * preservando exatamente o fuso horário local do usuário (sem conversões indevidas via toISOString).
 */
export function formatDateToLocalInput(date: Date): string {
  const pad = (n: number) => n.toString().padStart(2, "0");
  const year = date.getFullYear();
  const month = pad(date.getMonth() + 1);
  const day = pad(date.getDate());
  const hours = pad(date.getHours());
  const minutes = pad(date.getMinutes());
  return `${year}-${month}-${day}T${hours}:${minutes}`;
}

/**
 * Formata um objeto Date para o formato YYYY-MM-DD usando a data local (sem avançar o dia em fusos negativos à noite).
 */
export function formatLocalDate(date: Date = new Date()): string {
  const pad = (n: number) => n.toString().padStart(2, "0");
  const year = date.getFullYear();
  const month = pad(date.getMonth() + 1);
  const day = pad(date.getDate());
  return `${year}-${month}-${day}`;
}

/** "2026-11-30" → "30/11/2026", sem passar por Date (evita virar o dia por fuso). */
export function formatIsoDate(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : iso;
}

/**
 * Dia local daqui a `days` dias, em "YYYY-MM-DD". Nunca use `toISOString().split("T")[0]` para
 * isso: é a data em UTC, e no Brasil, depois das 21h, UTC já é "amanhã" (cada dia sai deslocado +1).
 */
export function localDateAfter(days: number, from: Date = new Date()): string {
  const d = new Date(from);
  d.setDate(d.getDate() + days);
  return formatLocalDate(d);
}
