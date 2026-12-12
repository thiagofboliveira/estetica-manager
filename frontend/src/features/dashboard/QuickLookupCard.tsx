import { Link } from "react-router-dom";
import { IconArrowRight, IconCalendar, IconClipboard } from "@/ui/icons";
import styles from "./QuickRegisterCard.module.css";

/** Atalhos de consulta na home, ao lado dos cadastros: o que ela mais procura no dia. */
export function QuickLookupCard() {
  return (
    <section className={styles.wrap} aria-label="Consulta rápida">
      <h2 className={styles.title}>Consulta rápida</h2>
      <div className={styles.actions}>
        <Link to="/agenda?visao=lista" className={`${styles.action} tap-target`}>
          <span className={styles.icon}>
            <IconCalendar width="18" height="18" />
          </span>
          <span className={styles.text}>
            <strong>Agendamentos em ordem</strong>
            <span>Próximos 7 dias, confirmados ou não</span>
          </span>
          <IconArrowRight width="16" height="16" />
        </Link>
        <Link to="/anamnese?aba=fichas" className={`${styles.action} tap-target`}>
          <span className={styles.icon}>
            <IconClipboard width="18" height="18" />
          </span>
          <span className={styles.text}>
            <strong>Fichas de anamnese</strong>
            <span>As fichas que as clientes já preencheram</span>
          </span>
          <IconArrowRight width="16" height="16" />
        </Link>
      </div>
    </section>
  );
}
