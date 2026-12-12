import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { formatBRL, formatRate } from "@/lib/money/format";
import { money, rate } from "@/lib/money/money";
import { useProcedureRanking } from "@/features/dashboard/hooks";
import { IconSparkles } from "@/ui/icons";
import { longMonthLabel, monthDateRange } from "./monthlySeries";
import chartStyles from "@/features/dashboard/charts.module.css";
import styles from "./MonthlyEvolution.module.css";

type Props = {
  /** Meses disponíveis (YYYY-MM), do mais antigo ao atual. */
  monthOptions: string[];
  selected: string;
  onSelect: (yearMonth: string) => void;
  scope?: "me" | "clinic";
  professional_id?: string;
};

export function MonthlyProcedureTable({ monthOptions, selected, onSelect, scope, professional_id }: Props) {
  const range = monthDateRange(selected);
  const query = useProcedureRanking({
    period: "custom",
    date_from: range.from,
    date_to: range.to,
    page: 1,
    page_size: 100,
    scope,
    professional_id,
  });

  return (
    <section className={chartStyles.card} aria-label="Resultado por procedimento">
      <div className={chartStyles.header}>
        <div className={chartStyles.iconBadge}>
          <IconSparkles width="16" height="16" />
        </div>
        <h3 className={chartStyles.title}>Por procedimento</h3>
      </div>
      <p className={chartStyles.subtitle}>
        Quantidade de atendimentos concluídos, faturamento, lucro real e margem em {longMonthLabel(selected)}.
      </p>

      <label className={styles.selectLabel}>
        Mês
        <select className={styles.monthSelect} value={selected} onChange={(e) => onSelect(e.target.value)}>
          {[...monthOptions].reverse().map((ym) => (
            <option key={ym} value={ym}>
              {longMonthLabel(ym)}
            </option>
          ))}
        </select>
      </label>

      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando procedimentos…</p>}
        empty={
          <EmptyState
            tone="filtered"
            title={`Sem vendas em ${longMonthLabel(selected)}`}
            body="Escolha outro mês para ver o resultado por procedimento."
          />
        }
        isEmpty={(d) => d.rows.length === 0}
      >
        {(ranking) => (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Procedimento</th>
                  <th scope="col" className="text-right">Qtd.</th>
                  <th scope="col" className="text-right">Faturamento</th>
                  <th scope="col" className="text-right">Lucro real</th>
                  <th scope="col" className="text-right">Margem</th>
                </tr>
              </thead>
              <tbody>
                {ranking.rows.map((row) => (
                  <tr key={row.procedure_id}>
                    <th scope="row" className="font-semibold">{row.procedure_name}</th>
                    <td className="text-right">{row.session_count}</td>
                    <td className="text-right">{formatBRL(money(row.gross_revenue))}</td>
                    <td className="text-right font-semibold text-accent">{formatBRL(money(row.net_profit))}</td>
                    <td className="text-right">{row.margin != null ? formatRate(rate(row.margin)) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AsyncBoundary>
    </section>
  );
}
