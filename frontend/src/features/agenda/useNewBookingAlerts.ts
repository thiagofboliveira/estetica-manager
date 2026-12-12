import { useEffect } from "react";
import { toast } from "@/ui/ToastContext";
import { showSystemNotification } from "@/lib/notifications";
import { autoEnablePush, syncPushSubscription } from "@/lib/push";
import { usePendingBookings } from "./hooks";

const SEEN_KEY = "estetica:seen-pending-bookings";

function loadSeen(): Set<string> | null {
  try {
    const raw = localStorage.getItem(SEEN_KEY);
    return raw ? new Set(JSON.parse(raw) as string[]) : null;
  } catch {
    return null;
  }
}

/**
 * Avisa (toast + popup do sistema) quando surge agendamento pendente que ainda
 * não foi visto neste aparelho. Na primeira execução só registra a base —
 * não dispara aviso para agendamentos que já existiam.
 */
export function useNewBookingAlerts() {
  const { data } = usePendingBookings();

  useEffect(() => {
    void syncPushSubscription();
    return autoEnablePush(() => window.dispatchEvent(new Event("push-status-changed")));
  }, []);

  useEffect(() => {
    if (!data) return;
    const seen = loadSeen();
    const currentIds = data.map((b) => b.id);
    if (seen === null) {
      localStorage.setItem(SEEN_KEY, JSON.stringify(currentIds));
      return;
    }
    const fresh = data.filter((b) => !seen.has(b.id));
    // Mantém só ids ainda pendentes (confirmados/cancelados saem) + os novos.
    localStorage.setItem(SEEN_KEY, JSON.stringify(currentIds));
    if (fresh.length === 0) return;

    const first = fresh[0];
    const who = first.patient_name ?? first.patient_name_hint ?? "Nova paciente";
    const when = new Date(first.scheduled_at).toLocaleString("pt-BR", {
      weekday: "short",
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
    const title =
      fresh.length === 1 ? "Novo agendamento" : `${fresh.length} novos agendamentos`;
    const body =
      fresh.length === 1
        ? `${who} — ${first.procedure_name ?? "Procedimento"} em ${when}`
        : `${who} e mais ${fresh.length - 1}. Confirme no Início, em Confirmações de Presença.`;
    toast.show(`${title}: ${body}`, "info", 8000);
    void showSystemNotification(title, body);
  }, [data]);
}
