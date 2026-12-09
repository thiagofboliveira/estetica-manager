import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { IconArrowRight, IconCalendar, IconCheck } from "@/ui/icons";
import { disablePush, enablePush, getPushStatus, type PushStatus } from "@/lib/push";
import { toast } from "@/ui/ToastContext";
import { useConfirmSession, usePendingBookings } from "@/features/agenda/hooks";
import styles from "./AgendaSummary.module.css";

type Props = { todayCount: number; todayLoading: boolean };

const fmt = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", {
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });

/** Resumo da agenda no topo da home: consultas de hoje + novos agendamentos a confirmar. */
export function AgendaSummary({ todayCount, todayLoading }: Props) {
  const pendingQuery = usePendingBookings();
  const confirm = useConfirmSession();
  const [push, setPush] = useState<PushStatus | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void getPushStatus().then(setPush);
  }, []);

  async function toggle(action: () => Promise<PushStatus>) {
    setBusy(true);
    try {
      setPush(await action());
    } catch {
      toast.error("Não foi possível alterar as notificações. Tente de novo.");
    } finally {
      setBusy(false);
    }
  }
  const pending = pendingQuery.data ?? [];

  return (
    <section className={styles.wrap} aria-label="Resumo da agenda">
      <div className={styles.stats}>
        <Link to="/agenda" className={styles.stat}>
          <IconCalendar width="20" height="20" />
          <span className={styles.num}>{todayLoading ? "…" : todayCount}</span>
          <span className={styles.label}>
            {todayCount === 1 ? "consulta hoje" : "consultas hoje"}
          </span>
        </Link>
        <div className={`${styles.stat} ${pending.length > 0 ? styles.statAlert : ""}`}>
          <IconCheck width="20" height="20" />
          <span className={styles.num}>{pendingQuery.isPending ? "…" : pending.length}</span>
          <span className={styles.label}>
            {pending.length === 1 ? "agendamento a confirmar" : "agendamentos a confirmar"}
          </span>
        </div>
      </div>

      {pending.length > 0 && (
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
      )}

      {push === "off" && (
        <button
          type="button"
          className={styles.notifyBtn}
          disabled={busy}
          onClick={() => void toggle(enablePush)}
        >
          🔔 Avisar-me quando chegar agendamento novo (mesmo com o app fechado)
        </button>
      )}
      {push === "on" && (
        <p className={styles.hint}>
          🔔 Avisos de agendamento novo ativados neste aparelho.{" "}
          <button
            type="button"
            className={styles.linkBtn}
            disabled={busy}
            onClick={() => void toggle(disablePush)}
          >
            Desativar
          </button>
        </p>
      )}
      {push === "denied" && (
        <p className={styles.hint}>
          Notificações bloqueadas no navegador — libere nas configurações do site para ser avisada.
        </p>
      )}
    </section>
  );
}
