import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import type { AgendaItem } from "@/features/agenda/api";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import styles from "./Home.module.css";
import { Pager } from "./Pager";
import { clampPage } from "./paging";

const SOON_MS = 2 * 60 * 60 * 1000;
/** Quem já começou há pouco ainda é o atendimento "de agora". */
const STARTED_MS = 15 * 60 * 1000;
const ACTIVE = ["SCHEDULED", "CONFIRMED"];

/** Atendimentos por página no "Hoje". */
const TODAY_PAGE = 5;

function time(iso: string) {
  return new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}

/** Relógio de minuto em minuto, para o "Em 25 min" não envelhecer na tela. */
function useNow() {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 60_000);
    return () => clearInterval(id);
  }, []);
  return now;
}

export function NextAppointmentCard({ sessions }: { sessions: AgendaItem[] }) {
  const now = useNow();
  const next = sessions
    .filter((s) => {
      const diff = new Date(s.scheduled_at).getTime() - now;
      return ACTIVE.includes(s.status) && diff >= -STARTED_MS && diff <= SOON_MS;
    })
    .sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at))[0];
  if (!next) return null;

  const minutes = Math.round((new Date(next.scheduled_at).getTime() - now) / 60_000);
  const label =
    minutes <= 0 ? "Agora" : minutes < 60 ? `Em ${minutes} min` : `Em ${Math.floor(minutes / 60)}h${String(minutes % 60).padStart(2, "0")}`;
  const whatsapp = next.consent_whatsapp
    ? toWhatsAppUrl(next.patient_phone, next.confirmation_message ?? "")
    : null;
  const sale = new URLSearchParams();
  if (next.type === "BOOKING") sale.set("booking_id", next.id);
  if (next.patient_id) sale.set("patient_id", next.patient_id);
  if (next.procedure_id) sale.set("procedure_id", next.procedure_id);

  return (
    <section className={styles.next} aria-label="Próximo atendimento">
      <div className={styles.nextTime}>
        <span>{label}</span>
        <strong>{time(next.scheduled_at)}</strong>
      </div>
      <div className={styles.nextText}>
        <strong>{next.patient_name}</strong>
        <span>
          {next.procedure_name}
          {next.confirmed_at ? " · presença confirmada" : ""}
        </span>
        {next.risk_alerts?.map((alert) => (
          <span key={alert} className={styles.risk}>Atenção: {alert}</span>
        ))}
      </div>
      <div className={styles.nextActions}>
        {next.patient_id && (
          <Link to={`/pacientes/${next.patient_id}`} className={styles.outlineBtn}>Ficha</Link>
        )}
        {whatsapp && (
          <a href={whatsapp} target="_blank" rel="noreferrer" className={styles.outlineBtn}>WhatsApp</a>
        )}
        <Link to={`/vendas/nova?${sale}`} className={styles.primaryBtn}>Venda</Link>
      </div>
    </section>
  );
}

export function TodaySection({
  sessions,
  isLoading,
  isError,
  whose,
}: {
  sessions: AgendaItem[];
  isLoading: boolean;
  isError: boolean;
  /** De quem são os atendimentos ("toda a clínica", "só você"); null para quem atende sozinha. */
  whose?: string | null;
}) {
  const [page, setPage] = useState(0);
  const { pageCount, current } = clampPage(page, sessions.length, TODAY_PAGE);
  return (
    <section className={styles.card} aria-label="Hoje">
      <div className={styles.sectionHead}>
        <h2 className={styles.title}>Hoje</h2>
        {!isLoading && !isError && (
          <span className={styles.muted}>
            {sessions.length} {sessions.length === 1 ? "atendimento" : "atendimentos"}
            {whose ? ` · ${whose}` : ""}
          </span>
        )}
        {!isLoading && !isError && (
          <Pager compact page={current} pageCount={pageCount} onChange={setPage} label="Páginas da agenda de hoje" />
        )}
      </div>
      {isError ? (
        <p role="alert" className={styles.alert}>Não consegui carregar a agenda de hoje.</p>
      ) : isLoading ? (
        <p className={styles.muted}>Carregando agenda…</p>
      ) : sessions.length === 0 ? (
        <p className={styles.muted}>Nenhum atendimento marcado para hoje.</p>
      ) : (
        <ul className={styles.timeline}>
          {sessions.slice(current * TODAY_PAGE, (current + 1) * TODAY_PAGE).map((s) => (
            <li key={s.id}>
              <strong>{time(s.scheduled_at)}</strong>
              <div>
                <span>{s.patient_name}</span>
                <span className={styles.muted}>
                  {s.procedure_name}
                  {s.professional_name ? ` · ${s.professional_name}` : ""}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
      {!isLoading && !isError && (
        <Pager page={current} pageCount={pageCount} onChange={setPage} label="Páginas da agenda de hoje" />
      )}
      <div className={styles.links}>
        <Link to="/agenda?visao=lista">Ver próximos agendamentos →</Link>
        <Link to="/anamnese?aba=fichas">Fichas de anamnese →</Link>
      </div>
    </section>
  );
}
