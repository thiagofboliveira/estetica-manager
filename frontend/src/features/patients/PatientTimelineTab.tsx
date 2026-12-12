import type { ReactNode, SVGProps } from "react";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import {
  IconAlertTriangle,
  IconCalendar,
  IconClipboard,
  IconClock,
  IconCreditCard,
  IconGift,
  IconSparkles,
} from "@/ui/icons";
import { formatBRL } from "@/lib/money/format";
import type { TimelineEvent, TimelineEventType } from "./timelineApi";
import { TYPE_LABEL, formatTimelineDate, isUpcoming, isWarning } from "./timelineFormat";
import { usePatientTimeline } from "./useTimeline";
import styles from "./PatientTimelineTab.module.css";

const ICONS: Record<TimelineEventType, (p: SVGProps<SVGSVGElement>) => ReactNode> = {
  SESSION: IconSparkles,
  SALE: IconCreditCard,
  BOOKING: IconCalendar,
  ANAMNESIS: IconClipboard,
  PHOTO: IconClock,
  LOYALTY: IconGift,
};

function TimelineItem({ event }: { event: TimelineEvent }) {
  const Icon = isWarning(event) ? IconAlertTriangle : ICONS[event.type];
  const upcoming = isUpcoming(event);
  return (
    <li className={`${styles.item} ${isWarning(event) ? styles.warning : ""}`}>
      <span className={styles.icon} aria-hidden="true">
        <Icon width={20} height={20} />
      </span>
      <div className={styles.body}>
        <p className={styles.meta}>
          <span className={styles.type}>{TYPE_LABEL[event.type]}</span>
          <time dateTime={event.occurred_at}>{formatTimelineDate(event.occurred_at)}</time>
          {upcoming && <span className={styles.badge}>Futuro</span>}
        </p>
        <p className={styles.title}>{event.title}</p>
        {event.detail && <p className={styles.detail}>{event.detail}</p>}
        {event.amount && <p className={styles.amount}>{formatBRL(event.amount)}</p>}
      </div>
    </li>
  );
}

export function PatientTimelineTab({ patientId }: { patientId: string }) {
  const query = usePatientTimeline(patientId);
  return (
    <div className={styles.container}>
      <p className={styles.note}>O histórico de mensagens não é registrado.</p>
      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando a linha do tempo…</p>}
        empty={<EmptyState title="Ainda não há nada na linha do tempo desta paciente" />}
        isEmpty={(d) => d.pages[0]?.items.length === 0}
      >
        {(data) => (
          <>
            <ol className={styles.list}>
              {data.pages
                .flatMap((p) => p.items)
                .map((e) => (
                  <TimelineItem key={`${e.type}-${e.ref_id}`} event={e} />
                ))}
            </ol>
            {query.hasNextPage && (
              <button
                type="button"
                className={`btn tap-target ${styles.more}`}
                onClick={() => query.fetchNextPage()}
                disabled={query.isFetchingNextPage}
              >
                {query.isFetchingNextPage ? "Carregando…" : "Carregar mais"}
              </button>
            )}
          </>
        )}
      </AsyncBoundary>
    </div>
  );
}
