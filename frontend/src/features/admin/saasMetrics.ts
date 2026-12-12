/** Rótulos (UI em português) dos códigos em inglês devolvidos por /super-admin/saas-metrics. */

export interface ClinicMetrics {
  clinic_id: string;
  name: string;
  is_active: boolean;
  subscription_status: string;
  trial_days_left: number | null;
  mrr: string;
  appointments_30d: number;
  sales_30d: number;
  last_activity_at: string | null;
  risk_reasons: string[];
}

export interface SaasMetrics {
  generated_at: string;
  totals: {
    mrr: string;
    clinics_total: number;
    status_counts: Record<string, number>;
    at_risk_count: number;
    appointments_30d: number;
    sales_30d: number;
  };
  clinics: ClinicMetrics[];
}

export interface ImpersonationAction {
  id: string;
  actor_id: string;
  target_id: string;
  method: string;
  path: string;
  status_code: number;
  created_at: string;
}

const STATUS_LABELS: Record<string, string> = {
  TRIAL: "Em teste",
  TRIAL_EXPIRED: "Teste vencido",
  ACTIVE: "Ativa",
  PAST_DUE: "Inadimplente",
  CANCELED: "Cancelada",
  EXPIRED: "Expirada",
  FREE_PASS: "Passe livre",
  NONE: "Sem assinatura",
};

const RISK_LABELS: Record<string, string> = {
  PAST_DUE: "Inadimplente",
  NO_RECENT_ACTIVITY: "Sem venda nem agendamento há 14 dias",
};

export const statusLabel = (code: string): string => STATUS_LABELS[code] ?? code;
export const riskLabel = (code: string): string => RISK_LABELS[code] ?? code;

export function trialLabel(daysLeft: number | null): string {
  if (daysLeft === null) return "—";
  return daysLeft === 1 ? "1 dia" : `${daysLeft} dias`;
}
