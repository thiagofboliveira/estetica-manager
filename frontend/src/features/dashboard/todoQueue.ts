import type { AgendaItem, PendingBooking, UnconfirmedSession } from "@/features/agenda/api";
import type { PatientRetentionCard } from "@/features/retention/api";
import type { OpenVial } from "@/features/vials/vialsApi";
import { cmp, money } from "@/lib/money/money";

export type TodoItem =
  | { kind: "hours"; key: string }
  | { kind: "booking"; key: string; booking: PendingBooking }
  | { kind: "outcome"; key: string; session: AgendaItem }
  | { kind: "confirm"; key: string; session: UnconfirmedSession }
  | { kind: "vial"; key: string; vial: OpenVial }
  | { kind: "return"; key: string; card: PatientRetentionCard };

/** Retornos que ainda pedem contato: já chamada, agendada ou recusada sai da fila. */
export function returnsToCall(cards: PatientRetentionCard[]): PatientRetentionCard[] {
  return cards
    .filter((c) => {
      const { timing, status } = c.primary_opportunity;
      return (timing === "DUE" || timing === "OVERDUE") && (status === "OPEN" || status === "NO_RESPONSE");
    })
    .sort((a, b) => {
      const aLate = a.primary_opportunity.timing === "OVERDUE";
      const bLate = b.primary_opportunity.timing === "OVERDUE";
      if (aLate !== bLate) return aLate ? -1 : 1;
      return cmp(money(b.total_potential_value || "0.00"), money(a.total_potential_value || "0.00"));
    });
}

/**
 * Fila única do Início, na ordem de urgência: link de agendamento fechado por falta de
 * horário, quem agendou e espera resposta, atendimento passado sem desfecho, presença de
 * amanhã, frasco vencendo e, por último, retornos (a lista mais longa, que não pode
 * empurrar o resto para fora dos primeiros itens).
 *
 * Usa as mesmas fontes dos avisos da Agenda: o Início não pode dizer "nada pendente"
 * enquanto a Agenda cobra um desfecho.
 */
export function buildTodoQueue(input: {
  bookings: PendingBooking[];
  unconfirmed: UnconfirmedSession[];
  vials: OpenVial[];
  cards: PatientRetentionCard[];
  /** Atendimentos passados sem desfecho (os mesmos do aviso da Agenda). */
  awaitingOutcome?: AgendaItem[];
  /** false = horário nunca salvo: o link público está fechado. */
  hoursConfigured?: boolean;
}): TodoItem[] {
  const bookingIds = new Set(input.bookings.map((b) => b.id));
  return [
    ...(input.hoursConfigured === false ? [{ kind: "hours", key: "hours" } as TodoItem] : []),
    ...[...input.bookings]
      .sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at))
      .map((booking): TodoItem => ({ kind: "booking", key: `booking:${booking.id}`, booking })),
    ...(input.awaitingOutcome ?? [])
      // Reserva ainda sem resposta já aparece como "Agendou pela página".
      .filter((s) => !bookingIds.has(s.id))
      .sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at))
      .map((session): TodoItem => ({ kind: "outcome", key: `outcome:${session.type}:${session.id}`, session })),
    ...input.unconfirmed
      // A mesma reserva não aparece duas vezes (aceitar já confirma).
      .filter((s) => !s.confirmed_at && !bookingIds.has(s.session_id))
      .map((session): TodoItem => ({ kind: "confirm", key: `confirm:${session.session_id}`, session })),
    ...input.vials
      .filter((v) => v.status === "OPEN" && (v.is_expired || v.days_remaining <= 5))
      .map((vial): TodoItem => ({ kind: "vial", key: `vial:${vial.id}`, vial })),
    ...returnsToCall(input.cards).map(
      (card): TodoItem => ({ kind: "return", key: `return:${card.primary_opportunity.id}`, card }),
    ),
  ];
}

/**
 * Os primeiros da fila: um de cada tipo por vez, para uma pilha de um tipo só
 * (dezenas de agendamentos, por exemplo) não esconder os outros. A ordem de
 * urgência entre os tipos se mantém.
 */
export function firstOfQueue(items: TodoItem[], limit: number): TodoItem[] {
  const seen: Partial<Record<TodoItem["kind"], number>> = {};
  const picked = new Set(
    items
      .map((item, position) => ({ item, position, turn: (seen[item.kind] = (seen[item.kind] ?? 0) + 1) }))
      .sort((a, b) => a.turn - b.turn || a.position - b.position)
      .slice(0, limit)
      .map((x) => x.item),
  );
  return items.filter((i) => picked.has(i));
}

/** Fila inteira na ordem de exibição paginada: a 1ª página é `firstOfQueue`
 *  (mistura os tipos para nada urgente ficar escondido) e o resto segue na
 *  ordem original. Nenhum item some nem se repete entre páginas. */
export function pagedQueueOrder(items: TodoItem[], pageSize: number): TodoItem[] {
  const first = firstOfQueue(items, pageSize);
  const firstSet = new Set(first);
  return [...first, ...items.filter((i) => !firstSet.has(i))];
}
