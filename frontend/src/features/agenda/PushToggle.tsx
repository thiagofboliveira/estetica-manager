import { useEffect, useState } from "react";
import { disablePush, enablePush, getPushStatus, type PushStatus } from "@/lib/push";
import { toast } from "@/ui/ToastContext";
import styles from "./PushToggle.module.css";

/** Liga/desliga o aviso de agendamento novo neste aparelho (fica no topo, junto do Modo Ocupado). */
export function PushToggle() {
  const [status, setStatus] = useState<PushStatus | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const refresh = () => void getPushStatus().then(setStatus);
    refresh();
    window.addEventListener("push-status-changed", refresh);
    return () => window.removeEventListener("push-status-changed", refresh);
  }, []);

  if (status === null || status === "unsupported") return null;

  const on = status === "on";
  const denied = status === "denied";

  async function toggle() {
    setBusy(true);
    try {
      setStatus(await (on ? disablePush() : enablePush()));
    } catch {
      toast.error("Não foi possível alterar as notificações. Tente de novo.");
    } finally {
      setBusy(false);
    }
  }

  const label = denied ? "Avisos bloqueados" : on ? "Avisos ativados" : "Avisos desativados";
  const title = denied
    ? "Notificações bloqueadas no navegador — libere nas configurações do site"
    : on
      ? "Clique para desativar o aviso de agendamento novo"
      : "Clique para ativar o aviso de agendamento novo";

  return (
    <button
      type="button"
      className={`${styles.btn} ${on ? styles.on : ""}`}
      onClick={() => void toggle()}
      disabled={busy || denied}
      title={title}
      aria-pressed={on}
    >
      <span aria-hidden>{on ? "🔔" : "🔕"}</span>
      <span className={styles.label}>{label}</span>
    </button>
  );
}
