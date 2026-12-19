import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  useAwaitingOutcome,
  useConfirmSession,
  usePendingBookings,
  useUnconfirmedSessions,
} from "@/features/agenda/hooks";
import { useWorkHours } from "@/features/schedule/hooks";
import type { AgendaItem } from "@/features/agenda/api";
import { RescheduleModal } from "@/features/agenda/RescheduleModal";
import { useAuth } from "@/lib/auth/AuthContext";
import { useRetentionCards, useUpdateRetentionOpportunity } from "@/features/retention/hooks";
import { useActiveVials } from "@/features/vials/useVials";
import { fillTemplate, firstName, MESSAGES } from "@/lib/constants/messages";
import { formatBRL } from "@/lib/money/format";
import { money, sum } from "@/lib/money/money";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import { toast } from "@/ui/ToastContext";
import { IconAlertTriangle, IconCalendar, IconClock, IconDroplet, IconTarget, IconWhatsApp } from "@/ui/icons";
import { Pager } from "./Pager";
import { clampPage } from "./paging";
import { buildTodoQueue, pagedQueueOrder, returnsToCall, type TodoItem } from "./todoQueue";
import { useDeferredAction } from "./useDeferredAction";
import styles from "./Home.module.css";

/** Pendências por página: 4 deixa o cartão da altura do "Hoje" num dia típico. */
const LIMIT = 4;

function when(iso: string) {
  return new Date(iso).toLocaleString("pt-BR", {
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function Row(props: {
  icon: ReactNode;
  tone: string;
  tag: string;
  title: string;
  detail: string;
  /** Toque no texto abre os detalhes. */
  to?: string;
  /** Deixa os botões irem para a linha de baixo (pergunta com duas respostas). */
  wrap?: boolean;
  children?: ReactNode;
}) {
  const text = (
    <>
      <span className={`${styles.tag} ${props.tone}`}>{props.tag}</span>
      <strong>{props.title}</strong>
      <span className={styles.muted}>{props.detail}</span>
    </>
  );
  return (
    <li className={`${styles.row} ${props.wrap ? styles.rowWrap : ""}`}>
      <span className={`${styles.rowIcon} ${props.tone}`}>{props.icon}</span>
      {props.to ? (
        <Link to={props.to} className={styles.rowText}>{text}</Link>
      ) : (
        <div className={styles.rowText}>{text}</div>
      )}
      <div className={styles.rowActions}>{props.children}</div>
    </li>
  );
}

export function TodoQueue({
  hideValues,
  onlyMine = false,
}: {
  hideValues: boolean;
  /** A tela ao lado mostra outra pessoa ou a clínica: deixa claro que as pendências são dela. */
  onlyMine?: boolean;
}) {
  const { user } = useAuth();
  const bookingsQuery = usePendingBookings();
  const unconfirmedQuery = useUnconfirmedSessions();
  const awaitingQuery = useAwaitingOutcome();
  const hoursQuery = useWorkHours();
  const cardsQuery = useRetentionCards();
  const vialsQuery = useActiveVials();
  const confirm = useConfirmSession();
  const updateOpportunity = useUpdateRetentionOpportunity();
  const deferred = useDeferredAction();
  const [done, setDone] = useState<string[]>([]);
  const [asking, setAsking] = useState<string | null>(null);
  const [page, setPage] = useState(0);
  // Pendência que foi remarcada por conversa: reagenda daqui mesmo (e avisa no WhatsApp).
  const [rescheduling, setRescheduling] = useState<AgendaItem | null>(null);

  const queries = [bookingsQuery, unconfirmedQuery, awaitingQuery, cardsQuery, vialsQuery];
  const isLoading = queries.some((q) => q.isLoading);
  const hasError = queries.some((q) => q.isError);

  const cards = cardsQuery.data ?? [];
  const items = buildTodoQueue({
    bookings: bookingsQuery.data ?? [],
    unconfirmed: unconfirmedQuery.data ?? [],
    vials: vialsQuery.data ?? [],
    cards,
    awaitingOutcome: awaitingQuery.data ?? [],
    // Recepção não tem link próprio de agendamento.
    hoursConfigured: user?.role === "receptionist" ? undefined : hoursQuery.data?.configured,
  }).filter((i) => !done.includes(i.key) && i.key !== deferred.pending?.key);
  const ordered = pagedQueueOrder(items, LIMIT);
  // Resolver itens encolhe a fila: nunca fica numa página que deixou de existir.
  const { pageCount, current: currentPage } = clampPage(page, ordered.length, LIMIT);
  const visible = ordered.slice(currentPage * LIMIT, (currentPage + 1) * LIMIT);
  const waiting = sum(
    returnsToCall(cards).map((c) => money(c.total_potential_value || "0.00")),
  );
  const hasReturns = items.some((i) => i.kind === "return");

  function hideWhileSaving(key: string) {
    setDone((d) => [...d, key]);
    return {
      onError: () => {
        setDone((d) => d.filter((k) => k !== key));
        toast.error("Não consegui salvar. Tenta de novo?");
      },
    };
  }

  function renderItem(item: TodoItem) {
    switch (item.kind) {
      case "hours":
        return (
          <Row key={item.key} icon={<IconClock width="18" height="18" />} tone={styles.bad}
            tag="Link de agendamento fechado" title="Defina seu horário de funcionamento"
            detail="Sem ele, as pacientes não conseguem marcar pelo seu link." to="/agenda/horarios">
            <Link to="/agenda/horarios" className={styles.primaryBtn}>Definir</Link>
          </Row>
        );
      case "outcome": {
        const s = item.session;
        return (
          <Row key={item.key} icon={<IconAlertTriangle width="18" height="18" />} tone={styles.warn}
            tag="Sem desfecho" title={s.patient_name} to="/agenda" wrap
            detail={`${s.procedure_name} · ${when(s.scheduled_at)}`}>
            <button type="button" className={styles.primaryBtn} onClick={() => setRescheduling(s)}
              aria-label={`Reagendar o atendimento de ${s.patient_name}`}>
              Reagendar
            </button>
            <Link to="/agenda" className={styles.softBtn}
              aria-label={`Registrar o que aconteceu no atendimento de ${s.patient_name}`}>
              Resolver
            </Link>
          </Row>
        );
      }
      case "booking": {
        const b = item.booking;
        const name = b.patient_name ?? b.patient_name_hint ?? "Contato novo";
        return (
          <Row key={item.key} icon={<IconCalendar width="18" height="18" />} tone={styles.warn}
            tag="Agendou pela página" title={name} to="/agenda?visao=lista"
            detail={`${b.procedure_name ?? "Procedimento"} · ${when(b.scheduled_at)}`}>
            <button type="button" className={styles.primaryBtn}
              onClick={() =>
                deferred.schedule({
                  key: item.key,
                  label: `Agendamento de ${name} aceito`,
                  run: () =>
                    confirm.mutate({ session_id: b.id, type: "BOOKING" }, hideWhileSaving(item.key)),
                })
              }>
              Aceitar
            </button>
          </Row>
        );
      }
      case "confirm": {
        const s = item.session;
        return (
          <Row key={item.key} icon={<IconWhatsApp width="18" height="18" />} tone={styles.good}
            tag="Confirmar presença" title={s.patient_name}
            detail={`${s.procedure_name} · ${when(s.scheduled_at)}`}>
            <a className={styles.softBtn} href={s.whatsapp_link} target="_blank" rel="noreferrer"
              aria-label={`Pedir confirmação a ${s.patient_name} no WhatsApp`}>
              WhatsApp
            </a>
          </Row>
        );
      }
      case "vial": {
        const v = item.vial;
        return (
          <Row key={item.key} icon={<IconDroplet width="18" height="18" />} tone={styles.neutral}
            tag="Estoque" title={v.medication_name} to="/estoque"
            detail={`${v.is_expired ? "Vencido" : `Vence em ${v.days_remaining} ${v.days_remaining === 1 ? "dia" : "dias"}`} · ${String(v.remaining_units).replace(/\.00$/, "")} ${v.unit_measure} sobrando`}>
          </Row>
        );
      }
      case "return": {
        const c = item.card;
        const opp = c.primary_opportunity;
        const late = opp.timing === "OVERDUE";
        const url = c.whatsapp_enabled
          ? toWhatsAppUrl(
              c.patient_phone,
              fillTemplate(MESSAGES.RETENTION.WHATSAPP_DEFAULT, {
                patient_name: firstName(c.patient_name),
                procedure_name: opp.procedure_name,
              }),
            )
          : null;
        const isAsking = asking === item.key;
        const days = Math.abs(opp.days_diff);
        return (
          <Row key={item.key} icon={<IconTarget width="18" height="18" />} tone={late ? styles.bad : styles.good}
            tag={late ? `Retorno · ${days} ${days === 1 ? "dia" : "dias"} atrasado` : "Retorno · na janela ideal"}
            title={c.patient_name} wrap={isAsking}
            detail={isAsking ? "Conseguiu chamar no WhatsApp?" : opp.procedure_name}>
            {isAsking ? (
              <>
                <button type="button" className={styles.outlineBtn} onClick={() => setAsking(null)}>
                  Ainda não
                </button>
                <button type="button" className={styles.primaryBtn}
                  onClick={() => {
                    const contactedAt = new Date().toISOString();
                    setAsking(null);
                    deferred.schedule({
                      key: item.key,
                      label: `Contato com ${c.patient_name} registrado`,
                      run: () =>
                        updateOpportunity.mutate(
                          {
                            id: opp.id,
                            payload: { status: "CONTACTED", contact_channel: "WHATSAPP", contacted_at: contactedAt },
                          },
                          hideWhileSaving(item.key),
                        ),
                    });
                  }}>
                  Chamei
                </button>
              </>
            ) : url ? (
              <a className={styles.softBtn} href={url} target="_blank" rel="noreferrer"
                aria-label={`Chamar ${c.patient_name} no WhatsApp`} onClick={() => setAsking(item.key)}>
                Chamar
              </a>
            ) : (
              <Link to="/relacionamento?fila=retorno" className={styles.textBtn}>Ver</Link>
            )}
          </Row>
        );
      }
    }
  }

  return (
    <section className={styles.card} aria-label="Para fazer agora">
      <div className={styles.sectionHead}>
        <h2 className={styles.title}>Para fazer agora</h2>
        {!isLoading && items.length > 0 && (
          <span className={styles.muted}>
            {items.length} {items.length === 1 ? "pendência" : "pendências"}
            {onlyMine ? " · só as suas" : ""}
          </span>
        )}
        {!isLoading && (
          <Pager compact page={currentPage} pageCount={pageCount} onChange={setPage} label="Páginas de pendências" />
        )}
      </div>

      {hasError && (
        <p role="alert" className={styles.alert}>Não consegui carregar parte das pendências.</p>
      )}

      {/* Só mostra com todas as fontes: linha que chega depois empurra o botão sob o dedo. */}
      {isLoading ? (
        <p className={styles.muted}>Carregando pendências…</p>
      ) : items.length > 0 ? (
        <ul className={styles.list}>{visible.map(renderItem)}</ul>
      ) : (
        !hasError && <p className={styles.muted}>Nada pendente. Bom atendimento!</p>
      )}

      {!isLoading && (
        <Pager page={currentPage} pageCount={pageCount} onChange={setPage} label="Páginas de pendências" />
      )}
      {!isLoading && hasReturns && !hideValues && (
        <span className={styles.muted}>{formatBRL(waiting)} em retornos esperando (estimado)</span>
      )}

      {deferred.pending && (
        <div role="status" className={styles.undoBar}>
          <span>{deferred.pending.label}</span>
          <button type="button" onClick={deferred.undo}>Desfazer</button>
        </div>
      )}

      {rescheduling && <RescheduleModal item={rescheduling} onClose={() => setRescheduling(null)} />}
    </section>
  );
}
