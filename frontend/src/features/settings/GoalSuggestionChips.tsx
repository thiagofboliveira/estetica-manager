import { formatBRL } from "@/lib/money/format";
import { money } from "@/lib/money/money";
import { useGoalSuggestion } from "./hooks";
import styles from "./GoalSuggestionChips.module.css";

/** Quem ainda não tem histórico continua com pontos de partida fixos. */
const STARTER_GOALS = ["5000.00", "10000.00", "20000.00"];

/**
 * RN-04: no lugar de botões fixos de R$ 5 mil a R$ 50 mil, a meta sugerida pelo histórico
 * dela (média dos últimos meses fechados com venda + 10%), calculada no backend.
 */
export function GoalSuggestionChips({ onPick }: { onPick: (value: string) => void }) {
  const query = useGoalSuggestion();
  const s = query.data;

  if (query.isPending) return <p className={styles.hint}>Calculando uma meta para você…</p>;

  if (s?.suggested_goal && s.average_revenue) {
    // Só entram meses fechados COM venda: "último mês" seria falso se o mais recente ficou vazio.
    const months = s.months_used === 1 ? "no seu mês recente com vendas" : `por mês, na média dos ${s.months_used} meses recentes com vendas`;
    return (
      <div className={styles.row}>
        <span className={styles.label}>Meta sugerida:</span>
        <button type="button" className={styles.chip} onClick={() => onPick(s.suggested_goal!)}>
          {formatBRL(money(s.suggested_goal))}
        </button>
        <p className={styles.hint}>
          Você faturou {formatBRL(money(s.average_revenue))} {months}. A sugestão é 10% a mais.
        </p>
      </div>
    );
  }

  return (
    <div className={styles.row}>
      <span className={styles.label}>Para começar:</span>
      {STARTER_GOALS.map((v) => (
        <button key={v} type="button" className={styles.chipMuted} onClick={() => onPick(v)}>
          {formatBRL(money(v))}
        </button>
      ))}
      <p className={styles.hint}>Depois do primeiro mês com vendas, sugerimos uma meta pelo seu histórico.</p>
    </div>
  );
}
