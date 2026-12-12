import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { formatBRL } from "@/lib/money/format";
import { money } from "@/lib/money/money";
import { centsToMoney } from "@/lib/money/parse";
import { useMonthlySeries } from "@/features/dashboard/hooks";
import { IconWallet } from "@/ui/icons";
import { formatAxisCents, isSeriesAllZero, longMonthLabel, toChartRows } from "./monthlySeries";
import chartStyles from "@/features/dashboard/charts.module.css";
import styles from "./MonthlyEvolution.module.css";

export const MONTH_OPTIONS = [3, 6, 12] as const;

type Props = {
  months: number;
  onMonthsChange: (n: number) => void;
  scope?: "me" | "clinic";
  professional_id?: string;
};

const GROSS_FILL = "url(#grossPattern)";
const NET_FILL = "var(--accent)";

export function MonthlyEvolutionChart({ months, onMonthsChange, scope, professional_id }: Props) {
  const query = useMonthlySeries({ months, scope, professional_id });

  return (
    <section className={chartStyles.card} aria-label="Evolução mês a mês">
      <div className={chartStyles.header}>
        <div className={chartStyles.iconBadge}>
          <IconWallet width="16" height="16" />
        </div>
        <h3 className={chartStyles.title}>Evolução mês a mês</h3>
      </div>
      <p className={chartStyles.subtitle}>
        Faturamento (barra listrada) e lucro real (barra cheia) de cada mês. Vendas canceladas ficam de fora.
      </p>

      <div className={styles.monthsGroup} role="group" aria-label="Quantidade de meses">
        {MONTH_OPTIONS.map((n) => (
          <button
            key={n}
            type="button"
            className={`${styles.monthsBtn} ${months === n ? styles.monthsBtnActive : ""}`}
            aria-pressed={months === n}
            onClick={() => onMonthsChange(n)}
          >
            {n} meses
          </button>
        ))}
      </div>

      <AsyncBoundary
        query={query}
        skeleton={<div className={chartStyles.emptyChart}>Carregando evolução…</div>}
        empty={null}
        isEmpty={() => false}
      >
        {(data) => {
          if (!data.has_any_data) {
            return (
              <EmptyState
                tone="first-run"
                title="Ainda não há vendas"
                body="Registre sua primeira venda e eu mostro quanto sobrou pra você, mês a mês."
              />
            );
          }
          if (isSeriesAllZero(data.points)) {
            return (
              <EmptyState
                tone="filtered"
                title={`Sem vendas nos últimos ${months} meses`}
                body="Tente um período maior para ver o histórico."
              />
            );
          }
          const rows = toChartRows(data.points);
          return (
            <>
              <ul className={styles.legend} aria-hidden="true">
                <li>
                  <svg width="18" height="18" viewBox="0 0 18 18">
                    <rect width="18" height="18" rx="3" fill={GROSS_FILL} stroke="var(--text-muted)" />
                  </svg>
                  Faturamento
                </li>
                <li>
                  <svg width="18" height="18" viewBox="0 0 18 18">
                    <rect width="18" height="18" rx="3" fill={NET_FILL} />
                  </svg>
                  Lucro real
                </li>
              </ul>

              <div className={chartStyles.chartWrap} role="img" aria-label={`Gráfico de barras: faturamento e lucro real dos últimos ${months} meses. Os valores estão na tabela abaixo.`}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={rows} margin={{ left: 0, right: 8, top: 8 }}>
                    <defs>
                      <pattern id="grossPattern" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                        <rect width="6" height="6" fill="var(--bg-card)" />
                        <rect width="3" height="6" fill="var(--text-muted)" />
                      </pattern>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                    <XAxis dataKey="label" interval={0} tick={{ fill: "var(--text)", fontSize: 12 }} stroke="var(--border)" />
                    <YAxis
                      width={56}
                      tickFormatter={(v: number) => formatAxisCents(v)}
                      tick={{ fill: "var(--text-muted)", fontSize: 11 }}
                      stroke="var(--border)"
                    />
                    <Tooltip
                      cursor={{ fill: "var(--bg-subtle)" }}
                      contentStyle={{
                        background: "var(--bg-card)",
                        border: "1px solid var(--border)",
                        borderRadius: 8,
                        fontSize: 13,
                        color: "var(--text-h)",
                      }}
                      labelFormatter={(_l, items) =>
                        items?.[0] ? longMonthLabel(items[0].payload.yearMonth) : ""
                      }
                      formatter={(value, name) => [formatBRL(centsToMoney(Number(value))), name]}
                    />
                    <Bar dataKey="grossCents" name="Faturamento" fill={GROSS_FILL} stroke="var(--text-muted)" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="netCents" name="Lucro real" fill={NET_FILL} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <details className={styles.details}>
                <summary>Ver valores em tabela</summary>
                <div className="table-responsive">
                  <table className="data-table">
                    <caption className={styles.srOnly}>Faturamento e lucro real por mês</caption>
                    <thead>
                      <tr>
                        <th scope="col">Mês</th>
                        <th scope="col" className="text-right">Faturamento</th>
                        <th scope="col" className="text-right">Lucro real</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.points.map((pt) => (
                        <tr key={pt.year_month}>
                          <th scope="row">{longMonthLabel(pt.year_month)}</th>
                          <td className="text-right">{formatBRL(money(pt.gross_revenue))}</td>
                          <td className="text-right">{formatBRL(money(pt.net_profit))}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </>
          );
        }}
      </AsyncBoundary>
    </section>
  );
}
