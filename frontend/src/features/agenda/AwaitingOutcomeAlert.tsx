import { useNavigate } from "react-router-dom";
import { isClinicAdmin } from "@/features/clinic-management/useClinicScope";
import { useAuth } from "@/lib/auth/AuthContext";
import { confirmDialog } from "@/ui/confirmDialog";
import { toast } from "@/ui/ToastContext";
import { IconAlertTriangle, IconCheck } from "@/ui/icons";
import { useAwaitingOutcome, useScheduleSession, useUpdateBooking } from "./hooks";
import type { AgendaItem } from "./api";
import { saleNavStateForBooking, saleUrlForBooking } from "./saleLink";
import styles from "./NoShowAlert.module.css";

const when = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", {
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });

/**
 * Atendimentos que já passaram e seguem "agendados". Sem o desfecho não nasce
 * oportunidade de retorno (I6) e não há baixa de estoque — por isso a agenda cobra.
 */
export function AwaitingOutcomeAlert() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { data } = useAwaitingOutcome();
  const updateSession = useScheduleSession();
  const updateBooking = useUpdateBooking();
  const items = data ?? [];
  if (items.length === 0) return null;

  async function setOutcome(item: AgendaItem, status: "COMPLETED" | "NO_SHOW") {
    const label = status === "COMPLETED" ? "concluído" : "falta";
    if (!(await confirmDialog(`Marcar o atendimento de ${item.patient_name} como ${label}?`))) return;
    try {
      if (item.type === "BOOKING") {
        await updateBooking.mutateAsync({ id: item.id, payload: { status: "NO_SHOW" } });
      } else {
        await updateSession.mutateAsync({ id: item.id, payload: { status } });
      }
    } catch {
      toast.error("Não foi possível registrar o desfecho.");
    }
  }

  function convert(item: AgendaItem) {
    navigate(saleUrlForBooking(item), { state: saleNavStateForBooking(item) });
  }

  return (
    <div className={styles.container} role="alert">
      <header className={styles.header}>
        <div className={styles.alertBadge}>
          <IconAlertTriangle width="16" height="16" />
        </div>
        <div>
          <strong>
            {items.length} atendimento{items.length === 1 ? "" : "s"}
            {/* Na visão da clínica a lista abaixo é de todas; este aviso é só da conta dela. */}
            {isClinicAdmin(user) ? (items.length === 1 ? " seu" : " seus") : ""} sem desfecho
          </strong>
          <div style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>
            Diga o que aconteceu. Concluir um atendimento vendido gera o retorno da paciente; reserva sem
            venda não gera.
          </div>
        </div>
      </header>
      <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexDirection: "column", gap: "10px" }}>
        {items.slice(0, 5).map((item) => (
          <li
            key={`${item.type}-${item.id}`}
            style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "12px", flexWrap: "wrap" }}
          >
            <div style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
              <strong>{item.patient_name}</strong>
              <span style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>
                {item.procedure_name} • {when(item.scheduled_at)}
              </span>
            </div>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
              {item.type === "SESSION" ? (
                <button type="button" className="button tap-target" onClick={() => void setOutcome(item, "COMPLETED")}>
                  <IconCheck width="14" height="14" />
                  <span>Concluído</span>
                </button>
              ) : (
                <button type="button" className="button tap-target" onClick={() => convert(item)}>
                  Concluir e cobrar
                </button>
              )}
              <button
                type="button"
                className="button button--ghost tap-target"
                onClick={() => void setOutcome(item, "NO_SHOW")}
              >
                Faltou
              </button>
            </div>
          </li>
        ))}
      </ul>
      {items.length > 5 && (
        <p style={{ margin: "10px 0 0", fontSize: "12.5px", color: "var(--text-muted)" }}>
          + {items.length - 5} mais. Ao resolver estes, os próximos aparecem.
        </p>
      )}
    </div>
  );
}
