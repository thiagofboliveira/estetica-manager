import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { formatLocalDate, localDateAfter } from "./date";

// Reproduz o bug do relatório em qualquer máquina: noite no Brasil, quando UTC já virou o dia.
const originalTz = process.env.TZ;
beforeAll(() => {
  process.env.TZ = "America/Sao_Paulo";
});
afterAll(() => {
  if (originalTz === undefined) delete process.env.TZ;
  else process.env.TZ = originalTz;
});

describe("localDateAfter (RB: sexta virava sábado à noite)", () => {
  // 10/12/2026 às 23h30 em São Paulo = 11/12 02h30 em UTC.
  const night = new Date(2026, 11, 10, 23, 30);

  it("à noite o dia local não anda para o dia seguinte", () => {
    expect(night.toISOString().slice(0, 10)).toBe("2026-12-11"); // o erro antigo: já "amanhã" em UTC
    expect(localDateAfter(0, night)).toBe("2026-12-10");
    expect(formatLocalDate(night)).toBe("2026-12-10");
  });

  it("cada dia seguinte é exatamente um dia depois, sem deslocamento", () => {
    expect([1, 2, 3].map((n) => localDateAfter(n, night))).toEqual(["2026-12-11", "2026-12-12", "2026-12-13"]);
  });

  it("vira mês e ano pelo calendário local", () => {
    expect(localDateAfter(1, new Date(2026, 11, 31, 23, 59))).toBe("2027-01-01");
  });
});
