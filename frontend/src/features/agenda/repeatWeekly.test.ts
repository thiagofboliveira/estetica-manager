import { describe, expect, it } from "vitest";
import { conflictingDates, pendingSessionsOf, weeklyDates } from "./repeatWeekly";

describe("weeklyDates (RA-07)", () => {
  it("repete no mesmo dia da semana e horário, de 7 em 7 dias", () => {
    expect(weeklyDates("2026-12-15T10:30", 3)).toEqual(["2026-12-15T10:30", "2026-12-22T10:30", "2026-12-29T10:30"]);
  });

  it("atravessa a virada do mês e do ano", () => {
    expect(weeklyDates("2026-12-29T09:00", 2)).toEqual(["2026-12-29T09:00", "2027-01-05T09:00"]);
  });

  it("entrada inválida ou contagem zero não gera nada", () => {
    expect(weeklyDates("", 3)).toEqual([]);
    expect(weeklyDates("2026-12-15T10:30", 0)).toEqual([]);
  });
});

describe("pendingSessionsOf", () => {
  const s = (id: string, item: string, seq: number, status: string, at: string | null = null) => ({
    id,
    sale_item_id: item,
    sequence_number: seq,
    status,
    scheduled_at: at,
  });

  it("só as pendentes sem horário do item, em ordem de sessão", () => {
    const all = [
      s("c", "A", 3, "PENDING"),
      s("a", "A", 1, "COMPLETED", "2026-12-01T10:00:00Z"),
      s("b", "A", 2, "PENDING"),
      s("x", "B", 1, "PENDING"),
      s("d", "A", 4, "PENDING", "2026-12-20T10:00:00Z"),
    ];
    expect(pendingSessionsOf(all, "A").map((x) => x.id)).toEqual(["b", "c"]);
  });
});

describe("conflictingDates", () => {
  const at = (iso: string, status: string, type = "SESSION") => ({ scheduled_at: new Date(iso).toISOString(), status, type });
  it("marca só a data que já tem atendimento ativo no mesmo instante", () => {
    const dates = ["2026-12-15T10:30", "2026-12-22T10:30"];
    const agenda = [at("2026-12-15T10:30", "CONFIRMED"), at("2026-12-22T10:30", "CANCELLED"), at("2026-12-22T11:00", "SCHEDULED")];
    expect([...conflictingDates(dates, agenda)]).toEqual(["2026-12-15T10:30"]);
  });
  it("reserva (booking) só conta enquanto está agendada", () => {
    const dates = ["2026-12-15T10:30"];
    expect(conflictingDates(dates, [at("2026-12-15T10:30", "SCHEDULED", "BOOKING")]).size).toBe(1);
    expect(conflictingDates(dates, [at("2026-12-15T10:30", "CONVERTED", "BOOKING")]).size).toBe(0);
  });
});
