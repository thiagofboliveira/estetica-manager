import { describe, expect, it } from "vitest";
import type { PatientRetentionCard } from "@/features/retention/api";
import { buildTodoQueue, firstOfQueue, pagedQueueOrder, returnsToCall, type TodoItem } from "./todoQueue";

function card(id: string, over: Partial<PatientRetentionCard["primary_opportunity"]>, value = "100.00") {
  return {
    patient_id: id,
    total_potential_value: value,
    primary_opportunity: { id, timing: "DUE", status: "OPEN", ...over },
  } as PatientRetentionCard;
}

describe("fila do Início", () => {
  it("tira da fila quem já foi chamada e quem ainda não está na janela", () => {
    const result = returnsToCall([
      card("chamada", { status: "CONTACTED" }),
      card("futura", { timing: "UPCOMING" }),
      card("aberta", {}),
    ]);
    expect(result.map((c) => c.patient_id)).toEqual(["aberta"]);
  });

  it("ordena atrasadas primeiro e depois pelo valor como número, não texto", () => {
    const result = returnsToCall([
      card("200", {}, "200.00"),
      card("1000", {}, "1000.00"),
      card("atrasada", { timing: "OVERDUE" }, "1.00"),
    ]);
    expect(result.map((c) => c.patient_id)).toEqual(["atrasada", "1000", "200"]);
  });

  it("não repete a reserva pendente na lista de confirmação e ignora frasco longe do vencimento", () => {
    const queue = buildTodoQueue({
      bookings: [{ id: "r1", scheduled_at: "2027-01-01" } as never],
      unconfirmed: [
        { session_id: "r1", confirmed_at: null } as never,
        { session_id: "s2", confirmed_at: null } as never,
      ],
      vials: [
        { id: "v1", status: "OPEN", days_remaining: 20, is_expired: false } as never,
        { id: "v2", status: "OPEN", days_remaining: 2, is_expired: false } as never,
      ],
      cards: [card("c", {})],
    });
    expect(queue.map((i) => i.key)).toEqual(["booking:r1", "confirm:s2", "vial:v2", "return:c"]);
  });

  it("um tipo lotado não esconde os outros nos primeiros itens", () => {
    const queue = buildTodoQueue({
      bookings: ["3", "1", "2", "4", "5", "6"].map((d) => ({ id: d, scheduled_at: `2027-01-0${d}` }) as never),
      unconfirmed: [],
      vials: [],
      cards: [card("c", {})],
    });
    expect(firstOfQueue(queue, 3).map((i) => i.key)).toEqual(["booking:1", "booking:2", "return:c"]);
  });

  it("cobra o atendimento sem desfecho que a Agenda mostra, logo após as reservas", () => {
    const queue = buildTodoQueue({
      bookings: [{ id: "r1", scheduled_at: "2027-01-01" } as never],
      unconfirmed: [{ session_id: "s2", confirmed_at: null } as never],
      vials: [],
      cards: [card("c", {})],
      awaitingOutcome: [
        { id: "s9", type: "SESSION", scheduled_at: "2026-12-10T13:00:00Z" } as never,
        { id: "s8", type: "SESSION", scheduled_at: "2026-12-09T13:00:00Z" } as never,
        // A reserva sem resposta não entra duas vezes.
        { id: "r1", type: "BOOKING", scheduled_at: "2026-12-08T13:00:00Z" } as never,
      ],
    });
    expect(queue.map((i) => i.key)).toEqual([
      "booking:r1",
      "outcome:SESSION:s8",
      "outcome:SESSION:s9",
      "confirm:s2",
      "return:c",
    ]);
  });

  it("avisa primeiro que o link está fechado quando o horário nunca foi salvo", () => {
    const base = { bookings: [], unconfirmed: [], vials: [], cards: [card("c", {})] };
    expect(buildTodoQueue({ ...base, hoursConfigured: false }).map((i) => i.key)).toEqual(["hours", "return:c"]);
    expect(buildTodoQueue({ ...base, hoursConfigured: true }).map((i) => i.key)).toEqual(["return:c"]);
    // Enquanto o horário carrega, não acusa link fechado.
    expect(buildTodoQueue(base).map((i) => i.key)).toEqual(["return:c"]);
  });
});


describe("pagedQueueOrder", () => {
  it("põe a 1ª página de firstOfQueue e o resto depois, sem perder nem repetir itens", () => {
    const items = Array.from({ length: 12 }, (_, n) => ({ key: `k${n}`, kind: n < 9 ? "booking" : "return" }) as TodoItem);
    const ordered = pagedQueueOrder(items, 5);
    expect(ordered).toHaveLength(12);
    expect(new Set(ordered.map((i) => i.key)).size).toBe(12);
    expect(ordered.slice(0, 5)).toEqual(firstOfQueue(items, 5));
  });
});
