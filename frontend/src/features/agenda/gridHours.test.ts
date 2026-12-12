import { describe, expect, it } from "vitest";
import { DEFAULT_GRID_HOURS, gridHours, isPastSlot } from "./gridHours";

const day = (start: string, end: string, is_open = true) => ({ is_open, start_time: start, end_time: end });

describe("gridHours", () => {
  it("o expediente 08:00–18:00 vira as linhas 8 a 17 (a grade não vai até as 20h)", () => {
    expect(gridHours([day("08:00:00", "18:00:00")])).toEqual([8, 9, 10, 11, 12, 13, 14, 15, 16, 17]);
  });

  it("fim com minutos ainda usa a linha da hora", () => {
    expect(gridHours([day("09:00:00", "18:30:00")])).toEqual([9, 10, 11, 12, 13, 14, 15, 16, 17, 18]);
  });

  it("usa o menor início e o maior fim entre os dias abertos; dia fechado não conta", () => {
    const hours = gridHours([day("10:00:00", "14:00:00"), day("08:00:00", "19:00:00"), day("06:00:00", "23:00:00", false)]);
    expect([hours[0], hours.at(-1)]).toEqual([8, 18]);
  });

  it("nunca esconde um atendimento fora do expediente", () => {
    expect(gridHours([day("08:00:00", "18:00:00")], [19])).toContain(19);
    expect(gridHours([day("08:00:00", "18:00:00")], [6])[0]).toBe(6);
  });

  it("sem expediente configurado cai no padrão", () => {
    expect(gridHours(undefined)).toEqual(DEFAULT_GRID_HOURS);
    expect(gridHours([day("08:00:00", "18:00:00", false)])).toEqual(DEFAULT_GRID_HOURS);
  });
});

describe("isPastSlot", () => {
  const now = new Date(2026, 11, 10, 14, 30); // 10/12 às 14h30
  it("dia passado inteiro e horas já terminadas são passado", () => {
    expect(isPastSlot("2026-12-08", 12, now)).toBe(true);
    expect(isPastSlot("2026-12-10", 13, now)).toBe(true);
  });
  it("a hora corrente e as futuras ainda podem ser agendadas", () => {
    expect(isPastSlot("2026-12-10", 14, now)).toBe(false);
    expect(isPastSlot("2026-12-10", 17, now)).toBe(false);
    expect(isPastSlot("2026-12-11", 8, now)).toBe(false);
  });
});

import { formatRowTime, gridRows, isPastRow } from "./gridHours";

describe("gridRows (RA-05)", () => {
  const hours = [9, 10, 11];

  it("de 30 em 30 minutos, 3 horas viram 6 linhas", () => {
    const rows = gridRows(hours, [], 30);
    expect(rows.map((r) => formatRowTime(r.minutes))).toEqual(["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]);
    expect(rows.every((r) => !r.covered && r.starting.length === 0)).toBe(true);
  });

  it("atendimento de 30 min às 10:00 deixa o 10:30 livre", () => {
    const rows = gridRows(hours, [{ startMinutes: 600, durationMinutes: 30 }], 30);
    expect(rows.find((r) => r.minutes === 600)?.starting).toEqual([0]);
    const r1030 = rows.find((r) => r.minutes === 630)!;
    expect(r1030.covered).toBe(false);
    expect(r1030.starting).toEqual([]);
  });

  it("atendimento de 90 min às 10:00 cobre o 10:30 e o 11:00, e o 11:30 fica livre", () => {
    const rows = gridRows(hours, [{ startMinutes: 600, durationMinutes: 90 }], 30);
    expect(rows.filter((r) => r.covered).map((r) => r.minutes)).toEqual([630, 660]);
    expect(rows.find((r) => r.minutes === 690)?.covered).toBe(false);
  });

  it("sem duração declarada usa 60 minutos", () => {
    const rows = gridRows(hours, [{ startMinutes: 540, durationMinutes: null }], 30);
    expect(rows.filter((r) => r.covered).map((r) => r.minutes)).toEqual([570]);
  });

  it("atendimento fora do passo cai na linha em que começa", () => {
    const rows = gridRows(hours, [{ startMinutes: 610, durationMinutes: 30 }], 30);
    expect(rows.find((r) => r.minutes === 600)?.starting).toEqual([0]);
  });

  it("passo de 15 e de 60", () => {
    expect(gridRows([9], [], 15)).toHaveLength(4);
    expect(gridRows([9, 10], [], 60)).toHaveLength(2);
  });

  it("linha que já terminou é passado; a em andamento não", () => {
    const now = new Date(2026, 11, 11, 10, 10);
    expect(isPastRow("2026-12-11", 600, 30, now)).toBe(false); // 10:00–10:30 em andamento
    expect(isPastRow("2026-12-11", 570, 30, now)).toBe(true); // 09:30–10:00
    expect(isPastRow("2026-12-10", 1200, 30, now)).toBe(true); // dia passado
  });
});
