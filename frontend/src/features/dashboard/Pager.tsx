import styles from "./Home.module.css";

/** Paginação das listas do Início: "‹ Anterior · Página X de Y · Próxima ›".
 *  Some quando tudo cabe numa página. Alvos de toque ≥ 48px. */
export function Pager({
  page,
  pageCount,
  onChange,
  label,
  compact = false,
}: {
  page: number;
  pageCount: number;
  onChange: (page: number) => void;
  label: string;
  /** "‹ 1/2 ›" no cabeçalho do cartão (computador). Sem isso: rodapé com
   *  "‹ Anterior · Página X de Y · Próxima ›" (celular, alvos de 48px). */
  compact?: boolean;
}) {
  if (pageCount <= 1) return null;
  if (compact) {
    return (
      <nav className={styles.pagerCompact} aria-label={label}>
        <button
          type="button"
          className={styles.pagerArrow}
          aria-label="Página anterior"
          disabled={page === 0}
          onClick={() => onChange(page - 1)}
        >
          ‹
        </button>
        <span aria-live="polite">
          {page + 1}/{pageCount}
        </span>
        <button
          type="button"
          className={styles.pagerArrow}
          aria-label="Próxima página"
          disabled={page === pageCount - 1}
          onClick={() => onChange(page + 1)}
        >
          ›
        </button>
      </nav>
    );
  }
  return (
    <nav className={styles.pager} aria-label={label}>
      <button
        type="button"
        className={styles.pagerBtn}
        disabled={page === 0}
        onClick={() => onChange(page - 1)}
      >
        ‹ Anterior
      </button>
      <span className={styles.muted} aria-live="polite">
        Página {page + 1} de {pageCount}
      </span>
      <button
        type="button"
        className={styles.pagerBtn}
        disabled={page === pageCount - 1}
        onClick={() => onChange(page + 1)}
      >
        Próxima ›
      </button>
    </nav>
  );
}
