import { useEffect, useState } from "react";
import { disablePush, enablePush, getPushStatus, type PushStatus } from "@/lib/push";
import { toast } from "@/ui/ToastContext";
import styles from "./PushToggle.module.css";

/** Liga/desliga o aviso de agendamento novo neste aparelho (fica no topo, junto de Horários livres). */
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

  const label = denied ? "Avisos bloqueados" : "Avisos";
  const title = denied
    ? "Notificações bloqueadas no navegador — libere nas configurações do site"
    : on
      ? "Aviso de agendamento novo ligado neste aparelho. Toque para desligar"
      : "Aviso de agendamento novo desligado neste aparelho. Toque para ligar";

  // RN-06: cara de interruptor (trilho + bolinha), estado legível sem depender só da cor.
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={denied ? label : `Avisos de agendamento ${on ? "ligados" : "desligados"}`}
      className={`${styles.btn} ${on ? styles.on : ""}`}
      onClick={() => void toggle()}
      disabled={busy || denied}
      title={title}
    >
      <span className={styles.label}>{label}</span>
      <span className={styles.track} aria-hidden>
        <span className={styles.knob} />
      </span>
      <span className={styles.state} aria-hidden>{denied ? "" : on ? "ligados" : "desligados"}</span>
    </button>
  );
}
