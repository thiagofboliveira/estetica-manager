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
