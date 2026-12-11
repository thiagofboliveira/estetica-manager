import { describe, expect, it } from "vitest";
import { buildIcs, icsEscape, icsUtc } from "./calendar";

describe("calendar .ics", () => {
  it("instante em UTC no formato do iCalendar", () => {
    expect(icsUtc(new Date("2026-12-10T14:05:09Z"))).toBe("20261210T140509Z");
  });

  it("escapa o que tem significado no formato", () => {
    expect(icsEscape("A, B; C\\D\nE")).toBe("A\\, B\; C\\\\D\\nE");
  });

  it("evento termina start + duração, com CRLF e UID", () => {
    const ics = buildIcs(
      {
        uid: "booking-1@lumina",
        title: "Limpeza de pele, com a Dra. Ana",
        description: "Agendamento confirmado.\nQualquer dúvida, chame no WhatsApp.",
        start: new Date("2026-12-10T14:00:00Z"),
        durationMinutes: 90,
      },
      new Date("2026-12-01T00:00:00Z"),
    );
    expect(ics.startsWith("BEGIN:VCALENDAR\r\n")).toBe(true);
    expect(ics.endsWith("END:VCALENDAR\r\n")).toBe(true);
    expect(ics).toContain("UID:booking-1@lumina\r\n");
    expect(ics).toContain("DTSTART:20261210T140000Z\r\n");
    expect(ics).toContain("DTEND:20261210T153000Z\r\n"); // 14:00 + 90 min
    expect(ics).toContain("SUMMARY:Limpeza de pele\\, com a Dra. Ana\r\n");
    expect(ics).toContain("DESCRIPTION:Agendamento confirmado.\\nQualquer dúvida\\, chame no WhatsApp.\r\n");
    expect(ics.replace(/\r\n/g, "")).not.toContain("\n"); // só CRLF, nunca LF solto
  });
});
