import { describe, expect, it } from "vitest";
import { chargeLabel, saleNavStateForBooking, saleUrlForBooking } from "./saleLink";
import type { AgendaItem } from "./api";

const item = (scheduled_at: string) =>
  ({
    id: "b1",
    patient_id: "p1",
    patient_name: "Ana Souza",
    procedure_id: "pr1",
    scheduled_at,
  }) as AgendaItem;

const NOW = new Date("2026-12-10T15:00:00Z");

describe("saleUrlForBooking", () => {
  it("atendimento que já passou: cobra e conclui", () => {
    const url = saleUrlForBooking(item("2026-12-10T13:00:00Z"), NOW);
    expect(url).toContain("booking_id=b1");
    expect(url).toContain("patient_id=p1");
    expect(url).not.toContain("patient_name"); // dado pessoal fora da URL
    expect(url).not.toContain("Ana");
    expect(url).toContain("procedure_id=pr1");
    expect(url).toContain("complete=1");
    expect(chargeLabel(item("2026-12-10T13:00:00Z"), NOW)).toBe("Concluir e cobrar");
  });

  it("atendimento futuro: só cobra, não conclui", () => {
    const url = saleUrlForBooking(item("2026-12-11T13:00:00Z"), NOW);
    expect(url).not.toContain("complete=1");
    expect(chargeLabel(item("2026-12-11T13:00:00Z"), NOW)).toBe("Cobrar agora");
  });
});

describe("saleNavStateForBooking", () => {
  it("o nome só viaja (no state) quando a reserva não tem cadastro", () => {
    expect(saleNavStateForBooking({ ...item("2026-12-10T13:00:00Z"), patient_id: null })).toEqual({
      patientName: "Ana Souza",
    });
    expect(saleNavStateForBooking(item("2026-12-10T13:00:00Z"))).toBeUndefined(); // tem patient_id
  });
});
