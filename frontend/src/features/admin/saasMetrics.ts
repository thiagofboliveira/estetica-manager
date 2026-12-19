/** Rótulos (UI em português) dos códigos em inglês devolvidos por /super-admin/saas-metrics. */

export interface ClinicMetrics {
  clinic_id: string;
  name: string;
  is_active: boolean;
  subscription_status: string;
  /** Passa pelo paywall hoje (mesma regra de /billing/status). */
  has_access: boolean;
  trial_days_left: number | null;
  mrr: string;
  appointments_30d: number;
  sales_30d: number;
  last_activity_at: string | null;
  risk_reasons: string[];
  /** De onde veio o cadastro (utm ou site de origem). null = sem registro. */
  signup_origin: string | null;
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
  actor_name: string | null;
  target_id: string;
  target_name: string | null;
  method: string;
  path: string;
  status_code: number;
  created_at: string;
}

/** Rótulos do estado da assinatura. O backend tem uma regra só
 * (app/domain/billing/subscription_state.py) e todas as telas usam estes rótulos. */
const STATUS_LABELS: Record<string, string> = {
  TRIAL: "Em teste",
  TRIAL_EXPIRED: "Teste vencido",
  ACTIVE: "Ativa",
  PAST_DUE: "Inadimplente",
  CANCELED: "Cancelada",
  FREE_PASS: "Passe livre",
  NONE: "Sem assinatura",
};

const RISK_LABELS: Record<string, string> = {
  PAST_DUE: "Inadimplente",
  NO_RECENT_ACTIVITY: "Sem venda nem agendamento há 14 dias",
};

export const statusLabel = (code: string | null | undefined): string =>
  code ? (STATUS_LABELS[code] ?? code) : "—";
export const riskLabel = (code: string): string => RISK_LABELS[code] ?? code;

export function trialLabel(daysLeft: number | null): string {
  if (daysLeft === null) return "—";
  return daysLeft === 1 ? "1 dia" : `${daysLeft} dias`;
}

// ---------------------------------------------------------------------------
// Log de auditoria em linguagem comum: "Thiago, como Fabiana, editou o perfil público".
// A tela nunca mostra id, rota nem código HTTP; só a frase e o resultado em palavras.
// ---------------------------------------------------------------------------

const ID = "[^/]+";

/** Ações conhecidas, conferidas antes da regra genérica. Caminho já sem /api/v1. */
const KNOWN_ACTIONS: Array<{ method: string; path: RegExp; text: string }> = [
  { method: "PATCH", path: /^\/users\/me\/public-profile$/, text: "editou o perfil público" },
  { method: "PUT", path: /^\/users\/me\/pix$/, text: "alterou a chave Pix" },
  { method: "POST", path: /^\/users\/me\/accept-terms$/, text: "aceitou os termos de uso" },
  { method: "POST", path: /^\/patients$/, text: "cadastrou uma paciente" },
  { method: "POST", path: /^\/patients\/import$/, text: "importou pacientes de uma planilha" },
  { method: "POST", path: new RegExp(`^/patients/${ID}/merge$`), text: "juntou duas fichas de paciente" },
  { method: "POST", path: new RegExp(`^/patients/${ID}/anonymize$`), text: "anonimizou uma paciente" },
  { method: "POST", path: new RegExp(`^/patients/${ID}/opt-out$`), text: "tirou uma paciente das mensagens" },
  { method: "POST", path: new RegExp(`^/patients/${ID}/photos`), text: "enviou uma foto de paciente" },
  { method: "DELETE", path: new RegExp(`^/patients/${ID}/photos`), text: "apagou uma foto de paciente" },
];

/** O que cada área do sistema é, para a regra genérica. */
const RESOURCES: Record<string, string> = {
  patients: "uma paciente",
  bookings: "um agendamento",
  schedule: "a agenda",
  sales: "uma venda",
  procedures: "um procedimento",
  "fixed-expenses": "uma despesa fixa",
  "variable-expenses": "uma despesa variável",
  "financial-settings": "as configurações financeiras",
  "payment-fee-rules": "uma taxa de pagamento",
  cash: "o caixa",
  campaigns: "uma campanha",
  loyalty: "o clube VIP",
  retention: "o relacionamento com pacientes",
  anamnesis: "uma anamnese",
  supplies: "um insumo",
  vials: "um frasco",
  users: "um usuário",
  billing: "a assinatura",
  push: "os avisos",
  ai: "um texto com IA",
  export: "uma exportação de dados",
};

const VERBS: Record<string, string> = {
  POST: "criou",
  PUT: "editou",
  PATCH: "editou",
  DELETE: "apagou",
};

/** "PATCH /api/v1/users/me/public-profile" vira "editou o perfil público". */
export function describeAction(method: string, path: string): string {
  const m = method.toUpperCase();
  const p = path.replace(/^\/api\/v1/, "").replace(/\/+$/, "");
  const known = KNOWN_ACTIONS.find((k) => k.method === m && k.path.test(p));
  if (known) return known.text;

  const segments = p.split("/").filter(Boolean);
  const noun = RESOURCES[segments[0] ?? ""];
  if (!noun) return "fez uma alteração";
  // POST em um item que já existe (ex.: /bookings/{id}/cancel) é mudança, não criação.
  const verb = m === "POST" && segments.length > 1 ? "alterou" : VERBS[m];
  return verb ? `${verb} ${noun}` : `mexeu em ${noun}`;
}

/** Primeiro nome; sem nome (conta apagada) vira uma descrição neutra. */
function firstName(name: string | null, fallback: string): string {
  const first = name?.trim().split(/\s+/)[0];
  return first ? first : fallback;
}

/** "Thiago, como Fabiana, editou o perfil público". */
export function describeImpersonation(a: ImpersonationAction): string {
  const actor = firstName(a.actor_name, "Alguém da plataforma");
  const target = firstName(a.target_name, "uma conta apagada");
  return `${actor}, como ${target}, ${describeAction(a.method, a.path)}`;
}

/** Resultado em palavras: feito, recusado ou falhou. */
export function actionResult(statusCode: number): string {
  if (statusCode >= 500) return "Falhou";
  if (statusCode >= 400) return "Recusado";
  return "Feito";
}
