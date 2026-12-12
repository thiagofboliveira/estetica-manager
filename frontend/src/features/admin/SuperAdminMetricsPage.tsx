import { useEffect, useState } from "react";
import styles from "./SuperAdminMetricsPage.module.css";
import { api } from "@/lib/http/client";
import { formatBRL } from "@/lib/money/format";
import { money } from "@/lib/money/money";
import {
  riskLabel,
  statusLabel,
  trialLabel,
  type ImpersonationAction,
  type SaasMetrics,
} from "./saasMetrics";

const dt = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });

export function SuperAdminMetricsPage() {
  const [data, setData] = useState<SaasMetrics | null>(null);
  const [actions, setActions] = useState<ImpersonationAction[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api.get<SaasMetrics>("/super-admin/saas-metrics"),
      api.get<ImpersonationAction[]>("/super-admin/impersonation-actions?limit=50"),
    ])
      .then(([m, a]) => {
        if (cancelled) return;
        setData(m);
        setActions(a);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Erro ao carregar métricas.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className={styles.container}>
      <h1 className={styles.title}>Métricas do negócio</h1>
      <p className={styles.subtitle}>Assinaturas, receita recorrente e sinais de risco por clínica</p>

      {error && <div className={styles.error}>{error}</div>}
      {loading && <div className={styles.empty}>Carregando métricas...</div>}

      {data && (
        <>
          <div className={styles.cards}>
            <div className={styles.card}>
              <div className={styles.cardLabel}>MRR (receita mensal recorrente)</div>
              <div className={styles.cardValue}>{formatBRL(money(data.totals.mrr))}</div>
              <div className={styles.cardHint}>Só assinaturas ativas; passe livre não conta</div>
            </div>
            <div className={styles.card}>
              <div className={styles.cardLabel}>Clínicas</div>
              <div className={styles.cardValue}>{data.totals.clinics_total}</div>
            </div>
            <div className={styles.card}>
              <div className={styles.cardLabel}>Em risco de cancelamento</div>
              <div className={styles.cardValue}>{data.totals.at_risk_count}</div>
            </div>
            <div className={styles.card}>
              <div className={styles.cardLabel}>Agendamentos (30 dias)</div>
              <div className={styles.cardValue}>{data.totals.appointments_30d}</div>
            </div>
            <div className={styles.card}>
              <div className={styles.cardLabel}>Vendas (30 dias)</div>
              <div className={styles.cardValue}>{data.totals.sales_30d}</div>
            </div>
          </div>

          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Clínica</th>
                  <th>Assinatura</th>
                  <th>Teste restante</th>
                  <th>MRR</th>
                  <th>Agend. 30d</th>
                  <th>Vendas 30d</th>
                  <th>Última atividade (venda ou agendamento)</th>
                  <th>Risco</th>
                </tr>
              </thead>
              <tbody>
                {data.clinics.map((c) => (
                  <tr key={c.clinic_id}>
                    <td>
                      {c.name}
                      {!c.is_active && " (inativa)"}
                    </td>
                    <td>{statusLabel(c.subscription_status)}</td>
                    <td>{trialLabel(c.trial_days_left)}</td>
                    <td>{formatBRL(money(c.mrr))}</td>
                    <td>{c.appointments_30d}</td>
                    <td>{c.sales_30d}</td>
                    <td>{c.last_activity_at ? dt(c.last_activity_at) : "Nenhuma"}</td>
                    <td className={c.risk_reasons.length ? styles.risk : styles.ok}>
                      {c.risk_reasons.length ? c.risk_reasons.map(riskLabel).join("; ") : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h2 className={styles.section}>Ações feitas ao usar &quot;Entrar como&quot;</h2>
          <p className={styles.subtitle}>
            Só alterações (criar, editar, apagar): data, quem, método, endereço e resultado. Sem conteúdo.
          </p>
          <div className={styles.tableWrap}>
            {actions.length === 0 ? (
              <div className={styles.empty}>Nenhuma alteração registrada.</div>
            ) : (
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>Quando</th>
                    <th>Super Admin</th>
                    <th>Visto como</th>
                    <th>Ação</th>
                    <th>Resultado</th>
                  </tr>
                </thead>
                <tbody>
                  {actions.map((a) => (
                    <tr key={a.id}>
                      <td>{dt(a.created_at)}</td>
                      <td>{a.actor_id.slice(0, 8)}</td>
                      <td>{a.target_id.slice(0, 8)}</td>
                      <td>
                        {a.method} {a.path}
                      </td>
                      <td>{a.status_code}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </div>
  );
}
