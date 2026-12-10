import { Link } from "react-router-dom";
import { IconArrowRight } from "@/ui/icons";
import { useConfirmSession, usePendingBookings } from "@/features/agenda/hooks";
import styles from "./AgendaSummary.module.css";

const fmt = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", {
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });

/**
 * Novos agendamentos a confirmar (o contador de hoje/amanhã já está nos cards abaixo).
 */
export function AgendaSummary() {
  const pendingQuery = usePendingBookings();
  const confirm = useConfirmSession();
  const pending = pendingQuery.data ?? [];

  if (pending.length === 0) return null;

  return (
    <section className={styles.wrap} aria-label="Novos agendamentos">
      {pending.length > 0 && (
        <>
          <h2 className={styles.title}>
            {pending.length} novo{pending.length === 1 ? "" : "s"} agendamento
            {pending.length === 1 ? "" : "s"} a confirmar
          </h2>
          <ul className={styles.list}>
            {pending.slice(0, 4).map((b) => (
              <li key={b.id} className={styles.item}>
                <div className={styles.info}>
                  <strong>{b.patient_name ?? b.patient_name_hint ?? "Paciente"}</strong>
                  <span>
                    {b.procedure_name ?? "Procedimento"} • {fmt(b.scheduled_at)}
                  </span>
                </div>
                <button
                  type="button"
                  className={`${styles.confirmBtn} tap-target`}
                  disabled={confirm.isPending}
                  onClick={() => confirm.mutate({ session_id: b.id, type: "BOOKING" })}
                >
                  Confirmar
                </button>
              </li>
            ))}
            {pending.length > 4 && (
              <li>
                <Link to="/agenda" className={styles.more}>
                  Ver mais {pending.length - 4} na agenda <IconArrowRight width="14" height="14" />
                </Link>
              </li>
            )}
          </ul>
        </>
      )}

    </section>
  );
}
