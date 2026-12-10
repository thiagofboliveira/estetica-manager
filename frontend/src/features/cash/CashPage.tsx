import { useState } from "react";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { formatBRL } from "@/lib/money/format";
import { money } from "@/lib/money/money";
import { formatLocalDate } from "@/lib/format/date";
import { shiftDay } from "./shiftDay";
import { useCashDay } from "./hooks";
import styles from "./CashPage.module.css";

const METHOD_LABEL: Record<string, string> = {
  PIX: "Pix",
  DEBIT: "Débito",
  CREDIT: "Crédito",
  CASH: "Dinheiro",
  TRANSFER: "Transferência",
};

const brl = (v: string) => formatBRL(money(v));

function dayLabel(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  const label = new Date(y, m - 1, d).toLocaleDateString("pt-BR", {
    weekday: "long",
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export function CashPage() {
  const today = formatLocalDate(new Date());
  const [day, setDay] = useState(today);
  const query = useCashDay(day);

  return (
    <div className="page">
      <header className="page__header">
        <h1 className="page__title">Caixa do dia</h1>
        <p className="page__subtitle">
          O que você vendeu, o que entra no dia e o que fica a receber. Imprima para fechar o dia.
        </p>
      </header>

      <div className={styles.nav}>
        <button type="button" className="button button--ghost tap-target" onClick={() => setDay(shiftDay(day, -1))}>
          ← Dia anterior
        </button>
        <label className={styles.date}>
          <span className={styles.srOnly}>Escolher dia</span>
          <input type="date" value={day} max={today} onChange={(e) => e.target.value && setDay(e.target.value)} />
        </label>
        <button
          type="button"
          className="button button--ghost tap-target"
          disabled={day >= today}
          onClick={() => setDay(shiftDay(day, 1))}
        >
          Próximo dia →
        </button>
        {day !== today && (
          <button type="button" className="button button--secondary tap-target" onClick={() => setDay(today)}>
            Hoje
          </button>
        )}
        <button type="button" className="button tap-target" onClick={() => window.print()}>
          🖨️ Imprimir fechamento
        </button>
      </div>

      <h2 className={styles.dayTitle}>{dayLabel(day)}</h2>

      <AsyncBoundary
        query={query}
        skeleton={<p>Calculando o caixa…</p>}
        empty={
          <EmptyState
            tone={query.data?.has_any_sale_ever ? "filtered" : "first-run"}
            title={query.data?.has_any_sale_ever ? "Nenhuma venda neste dia" : "Registre a primeira venda"}
            body={
              query.data?.has_any_sale_ever
                ? "Escolha outro dia para ver o caixa."
                : "Quando você registrar vendas, o caixa de cada dia aparece aqui."
            }
          />
        }
        isEmpty={(d) => d.sales_count === 0 && d.voided_count === 0 && d.expenses_count === 0}
      >
        {(d) => (
          <>
            <div className={styles.kpis}>
              <div className={styles.kpi}>
                <span>Vendido no dia</span>
                <strong>{brl(d.gross_total)}</strong>
                <small>
                  {d.sales_count} venda{d.sales_count === 1 ? "" : "s"}
                </small>
              </div>
              <div className={styles.kpi}>
                <span>Entra no dia (previsto)</span>
                <strong>{brl(d.received_on_the_day)}</strong>
                <small>Pix, débito, dinheiro e transferência, já sem taxa</small>
              </div>
              <div className={styles.kpi}>
                <span>A receber (previsto)</span>
                <strong>{brl(d.to_receive)}</strong>
                <small>Cartão de crédito, a prazo, já sem taxa</small>
              </div>
              <div className={styles.kpi}>
                <span>Taxas do dia</span>
                <strong>{brl(d.fee_total)}</strong>
                <small>Descontadas dos valores acima</small>
              </div>
              <div className={styles.kpi}>
                <span>Saídas do dia</span>
                <strong>{brl(d.expenses_total)}</strong>
                <small>
                  {d.expenses_count} despesa{d.expenses_count === 1 ? "" : "s"} do dia a dia
                </small>
              </div>
              <div className={styles.kpi}>
                <span>Saldo previsto do dia</span>
                <strong>{brl(d.expected_balance)}</strong>
                <small>Entra no dia menos as saídas</small>
              </div>
              <div className={styles.kpi}>
                <span>Lucro realizado</span>
                <strong>{brl(d.net_profit_total)}</strong>
                <small>Soma das vendas ativas do dia</small>
              </div>
            </div>

            {d.by_method.length > 0 && (
              <div className="table-responsive">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Forma</th>
                      <th>Vendas</th>
                      <th>Bruto</th>
                      <th>Taxa</th>
                      <th>Líquido</th>
                      <th>Quando cai</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.by_method.map((m) => (
                      <tr key={m.payment_method}>
                        <td>{METHOD_LABEL[m.payment_method] ?? m.payment_method}</td>
                        <td>{m.count}</td>
                        <td>{brl(m.gross)}</td>
                        <td>{brl(m.fee)}</td>
                        <td>
                          <strong>{brl(m.net)}</strong>
                        </td>
                        <td>{m.on_the_day ? "No dia" : "A prazo"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {d.voided_count > 0 && (
              <p className={styles.voided}>
                {d.voided_count} venda{d.voided_count === 1 ? "" : "s"} cancelada{d.voided_count === 1 ? "" : "s"} ou
                estornada{d.voided_count === 1 ? "" : "s"} neste dia ({brl(d.voided_gross)}). Fora dos totais acima.
              </p>
            )}

            <p className={styles.note}>
              <strong>Previsão, não extrato.</strong> O sistema não lê o seu banco: "entra no dia" é o que deve ter
              entrado pela forma de pagamento. Confira os recebimentos no app do banco. As saídas são as despesas
              que você registrou em Despesas › Do dia a dia; contas fixas mensais não entram aqui.
            </p>
          </>
        )}
      </AsyncBoundary>
    </div>
  );
}
