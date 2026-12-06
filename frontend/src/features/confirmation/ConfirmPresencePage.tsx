import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ApiError } from "@/lib/http/client";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import { IconCalendar, IconCheck, IconWhatsApp } from "@/ui/icons";
import { confirmationApi, type Presence } from "./api";
import styles from "./ConfirmPresencePage.module.css";

function formatWhen(iso: string, timeZone: string): string {
  const d = new Date(iso);
  const day = new Intl.DateTimeFormat("pt-BR", { timeZone, weekday: "long", day: "numeric", month: "long" }).format(d);
  const hour = new Intl.DateTimeFormat("pt-BR", { timeZone, hour: "2-digit", minute: "2-digit" }).format(d);
  return `${day.charAt(0).toUpperCase()}${day.slice(1)}, às ${hour}`;
}

/** PV-01: página que a paciente abre pelo lembrete do WhatsApp. Sem login. */
export function ConfirmPresencePage() {
  const { token = "" } = useParams();
  const [presence, setPresence] = useState<Presence | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    confirmationApi
      .get(token)
      .then((p) => alive && setPresence(p))
      .catch((err: unknown) => {
        if (!alive) return;
        setLoadError(
          err instanceof ApiError && err.status === 404
            ? "Este link de confirmação não é válido. Confira a mensagem que você recebeu."
            : "Não foi possível abrir a confirmação agora. Tente de novo em instantes.",
        );
      });
    return () => {
      alive = false;
    };
  }, [token]);

  async function confirm() {
    setSaving(true);
    setSaveError(null);
    try {
      setPresence(await confirmationApi.confirm(token));
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setPresence((p) => (p ? { ...p, state: "UNAVAILABLE" } : p));
      } else {
        setSaveError("Não foi possível confirmar agora. Tente de novo em instantes.");
      }
    } finally {
      setSaving(false);
    }
  }

  if (loadError) {
    return (
      <main className={styles.page}>
        <section className={styles.card}>
          <h1 className={styles.title}>Link inválido</h1>
          <p className={styles.muted}>{loadError}</p>
        </section>
      </main>
    );
  }

  if (!presence) {
    return (
      <main className={styles.page}>
        <section className={styles.card} aria-busy="true">
          <p className={styles.muted}>Carregando seu atendimento…</p>
        </section>
      </main>
    );
  }

  const greeting = presence.patient_first_name ? `Oi, ${presence.patient_first_name}!` : "Oi!";
  const rescheduleUrl =
    presence.booking_id && presence.booking_token
      ? `/agendamento/${presence.booking_id}?token=${encodeURIComponent(presence.booking_token)}`
      : null;
  const talkUrl = toWhatsAppUrl(
    presence.professional_phone,
    `Oi! Sobre meu atendimento de ${presence.procedure_name}:`,
  );

  return (
    <main className={styles.page}>
      <section className={styles.card} aria-live="polite">
        <p className={styles.from}>Atendimento com {presence.professional_name}</p>
        <h1 className={styles.title}>
          {presence.state === "CONFIRMED" ? "Presença confirmada" : greeting}
        </h1>

        {presence.scheduled_at && (
          <div className={styles.when}>
            <IconCalendar className={styles.whenIcon} width="24" height="24" aria-hidden="true" />
            <div>
              <span className={styles.whenDay}>{formatWhen(presence.scheduled_at, presence.timezone)}</span>
              <span className={styles.whenProc}>{presence.procedure_name}</span>
            </div>
          </div>
        )}

        {presence.state === "PENDING" && (
          <>
            <button type="button" className={styles.primary} onClick={confirm} disabled={saving}>
              {saving ? "Confirmando…" : "Confirmo minha presença"}
            </button>
            {saveError && <p className={styles.error} role="alert">{saveError}</p>}
          </>
        )}

        {presence.state === "CONFIRMED" && (
          <div className={styles.done}>
            <IconCheck width="20" height="20" aria-hidden="true" />
            <span>Obrigada! {presence.professional_name} já está sabendo.</span>
          </div>
        )}

        {presence.state === "UNAVAILABLE" && (
          <p className={styles.muted}>
            Este atendimento não está mais aguardando confirmação. Se precisar de algo, fale com{" "}
            {presence.professional_name}.
          </p>
        )}

        {presence.state !== "UNAVAILABLE" && rescheduleUrl && (
          <a className={styles.secondary} href={rescheduleUrl}>
            Preciso remarcar
          </a>
        )}
        {!rescheduleUrl && talkUrl && (
          <a className={styles.secondary} href={talkUrl} target="_blank" rel="noreferrer">
            <IconWhatsApp width="18" height="18" aria-hidden="true" />
            {presence.state === "PENDING" ? "Não vou conseguir ir" : `Falar com ${presence.professional_name}`}
          </a>
        )}
      </section>
    </main>
  );
}
