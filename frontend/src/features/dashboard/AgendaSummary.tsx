import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { IconArrowRight } from "@/ui/icons";
import { disablePush, enablePush, getPushStatus, type PushStatus } from "@/lib/push";
import { toast } from "@/ui/ToastContext";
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
 * O aviso por notificação liga sozinho (ver autoEnablePush); aqui só há o controle de desligar/religar.
 */
export function AgendaSummary() {
  const pendingQuery = usePendingBookings();
  const confirm = useConfirmSession();
  const [push, setPush] = useState<PushStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const pending = pendingQuery.data ?? [];

  useEffect(() => {
    const refresh = () => void getPushStatus().then(setPush);
    refresh();
    window.addEventListener("push-status-changed", refresh);
    return () => window.removeEventListener("push-status-changed", refresh);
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

  const showPushControl = push === "on" || push === "off" || push === "denied";
  if (pending.length === 0 && !showPushControl) return null;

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
      {push === "off" && (
        <p className={styles.hint}>
          Avisos de agendamento novo desativados.{" "}
          <button
            type="button"
            className={styles.linkBtn}
            disabled={busy}
            onClick={() => void toggle(enablePush)}
          >
            Ativar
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
