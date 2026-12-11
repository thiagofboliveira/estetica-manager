/** Evento de calendário (.ics, RFC 5545) para a paciente salvar o horário no Apple, Outlook ou Google. */

export type CalendarEvent = {
  uid: string;
  title: string;
  description?: string;
  start: Date;
  durationMinutes: number;
};

const pad = (n: number) => String(n).padStart(2, "0");

/** "20261210T140000Z": instante em UTC, sem separadores. */
export function icsUtc(d: Date): string {
  return (
    `${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}` +
    `T${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}${pad(d.getUTCSeconds())}Z`
  );
}

/** Vírgula, ponto e vírgula, barra invertida e quebra de linha têm significado no formato. */
export function icsEscape(text: string): string {
  return text.replace(/\\/g, "\\\\").replace(/;/g, "\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");
}

export function buildIcs(event: CalendarEvent, now: Date = new Date()): string {
  const end = new Date(event.start.getTime() + event.durationMinutes * 60_000);
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Lumina Estetica Manager//PT-BR//",
    "CALSCALE:GREGORIAN",
    "BEGIN:VEVENT",
    `UID:${event.uid}`,
    `DTSTAMP:${icsUtc(now)}`,
    `DTSTART:${icsUtc(event.start)}`,
    `DTEND:${icsUtc(end)}`,
    `SUMMARY:${icsEscape(event.title)}`,
    ...(event.description ? [`DESCRIPTION:${icsEscape(event.description)}`] : []),
    "END:VEVENT",
    "END:VCALENDAR",
  ];
  // O formato exige CRLF, inclusive depois da última linha.
  return lines.join("\r\n") + "\r\n";
}

export function downloadIcs(event: CalendarEvent, filename = "agendamento.ics"): void {
  const blob = new Blob([buildIcs(event)], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
