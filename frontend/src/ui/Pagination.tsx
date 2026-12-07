type Props = {
  page: number;
  pageSize: number;
  totalCount: number;
  onPageChange: (page: number) => void;
  /** Rótulos para o resumo, ex.: ["paciente", "pacientes"]. */
  noun: [singular: string, plural: string];
  ariaLabel: string;
  /** false quando o total não é de uma lista só (ex.: duas listas na mesma página): mostra só "Página X de Y". */
  showTotal?: boolean;
};

/**
 * Paginação única do produto. Some quando só há uma página. Rolar até o
 * topo ao trocar de página evita que ela fique olhando o fim da lista
 * nova — era o "scroll" que a paginação deveria eliminar.
 */
export function Pagination({ page, pageSize, totalCount, onPageChange, noun, ariaLabel, showTotal = true }: Props) {
  const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));
  if (totalPages <= 1) return null;

  function go(next: number) {
    onPageChange(Math.min(totalPages, Math.max(1, next)));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <nav className="pagination" aria-label={ariaLabel}>
      <button type="button" className="tap-target" onClick={() => go(page - 1)} disabled={page <= 1}>
        ← Anterior
      </button>
      <span className="pagination__status" aria-live="polite">
        Página {page} de {totalPages}
        {showTotal && ` · ${totalCount} ${totalCount === 1 ? noun[0] : noun[1]}`}
      </span>
      <button
        type="button"
        className="tap-target"
        onClick={() => go(page + 1)}
        disabled={page >= totalPages}
      >
        Próxima →
      </button>
    </nav>
  );
}
