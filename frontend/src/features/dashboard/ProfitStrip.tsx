import { Link } from "react-router-dom";
import { formatBRL } from "@/lib/money/format";
import { cmp, money, percentOf, sub, ZERO } from "@/lib/money/money";
import { IconEye, IconEyeOff } from "@/ui/icons";
import type { Dashboard } from "./api";
import styles from "./Home.module.css";

export function ProfitStrip({
  dashboard,
  hidden,
  onToggle,
}: {
  dashboard: Dashboard;
  hidden: boolean;
  onToggle: () => void;
}) {
  const month = new Date().toLocaleDateString("pt-BR", { month: "long" });
  const show = (value: string) => (hidden ? "R$ ••••" : formatBRL(money(value)));
  const { breakeven_remaining_amount: remaining, fixed_expenses_total: fixed } = dashboard;
  const estimate = dashboard.breakeven_remaining_sessions_estimate;
  const covered = remaining != null && cmp(money(remaining), ZERO) <= 0;
  // Só a largura da barra; o backend já garante 0 <= remaining.
  const coveredPercent =
    remaining != null && fixed != null && !covered
      ? Math.max(0, percentOf(sub(money(fixed), money(remaining)), money(fixed)))
      : 100;

  return (
    <section className={styles.profit} aria-label="Lucro do mês">
      <div className={styles.profitMain}>
        <span className={styles.muted}>Lucro real em {month}</span>
        <strong>{show(dashboard.net_profit_after_fixed_expenses ?? dashboard.net_profit)}</strong>
        <Link to="/relatorios" className={styles.reportsLink}>Ver o mês completo →</Link>
      </div>
      {remaining != null && fixed != null && (
        <div className={styles.breakeven}>
          {!hidden && (
            <div className={styles.bar} aria-hidden="true">
              <div style={{ width: `${coveredPercent}%` }} />
            </div>
          )}
          <span className={styles.muted}>
            {covered
              ? "Despesas fixas cobertas"
              : `Faltam ${show(remaining)} para as despesas fixas${estimate != null ? ` (~${estimate} atendimentos, estimado)` : ""}`}
          </span>
        </div>
      )}
      <span className={styles.muted}>
        Faturou <b>{show(dashboard.gross_revenue)}</b> em {dashboard.sale_count}{" "}
        {dashboard.sale_count === 1 ? "venda" : "vendas"}
      </span>
      <span className={styles.muted}>
        A receber <b>{show(dashboard.receivable_amount)}</b>
      </span>
      <button type="button" className={styles.eye} onClick={onToggle} aria-pressed={hidden}
        aria-label={hidden ? "Mostrar valores" : "Ocultar valores"}>
        {hidden ? <IconEyeOff width="18" height="18" /> : <IconEye width="18" height="18" />}
      </button>
    </section>
  );
}
