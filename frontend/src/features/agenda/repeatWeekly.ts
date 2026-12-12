import { formatDateToLocalInput } from "@/lib/format/date";

/**
 * RA-07: datas semanais a partir de `startLocal` ("YYYY-MM-DDTHH:mm", horário local do aparelho),
 * mesmo dia da semana e mesmo horário. A conta é no calendário local (`setDate`), não em
 * milissegundos, para o horário não deslizar numa mudança de horário de verão.
 */
export function weeklyDates(startLocal: string, count: number): string[] {
  const start = new Date(startLocal);
  if (Number.isNaN(start.getTime()) || count < 1) return [];
  return Array.from({ length: count }, (_, i) => {
    const d = new Date(start);
    d.setDate(d.getDate() + 7 * i);
    return formatDateToLocalInput(d);
  });
}

export type SessionRef = {
  id: string;
  sale_item_id: string;
  sequence_number: number;
  status: string;
  scheduled_at: string | null;
};

/** Sessões do item do pacote que ainda não têm horário, na ordem das sessões. */
export function pendingSessionsOf(sessions: SessionRef[], saleItemId: string): SessionRef[] {
  return sessions
    .filter((s) => s.sale_item_id === saleItemId && s.status === "PENDING" && !s.scheduled_at)
    .sort((a, b) => a.sequence_number - b.sequence_number);
}

const BUSY_STATUSES = new Set(["SCHEDULED", "CONFIRMED", "PENDING"]);

/**
 * Datas (de `dates`, "YYYY-MM-DDTHH:mm" local) em que já existe atendimento no mesmo instante.
 * O servidor só AVISA de conflito (cabeçalho X-Warnings, que o front não lê), então a conferência
 * é feita aqui, antes de agendar, e mostrada na lista. Não bloqueia: pode haver encaixe de propósito.
 */
export function conflictingDates(
  dates: string[],
  agenda: { scheduled_at: string; status: string; type: string }[],
): Set<string> {
  const busy = new Set(
    agenda
      .filter((a) => a.type === "BOOKING" ? a.status === "SCHEDULED" : BUSY_STATUSES.has(a.status))
      .map((a) => new Date(a.scheduled_at).getTime()),
  );
  return new Set(dates.filter((d) => busy.has(new Date(d).getTime())));
}
