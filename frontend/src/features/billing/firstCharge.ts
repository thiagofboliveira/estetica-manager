import { TRIAL_DAYS } from "./trial";

export type ChargeInfo = { trialRunning: boolean; daysLeft: number; firstCharge: Date };

/**
 * Quando cai a primeira cobrança — mesma regra do backend
 * (billing_service._checkout_with_asaas): se `agora < trial_ends_at`, vence em
 * trial_ends_at.date(); senão, amanhã. As datas são em UTC no backend, então
 * quem exibe deve formatar em UTC.
 *
 * Logada sem status carregado (ou com erro) → null: a tela não mostra data nem
 * dias. Um número errado é pior que nenhum número.
 */
export function firstChargeInfo(
  loggedIn: boolean,
  billing: { trial_ends_at: string; days_left_in_trial: number } | undefined,
  now: Date = new Date(),
): ChargeInfo | null {
  if (!loggedIn) {
    const d = new Date(now);
    d.setUTCDate(d.getUTCDate() + TRIAL_DAYS);
    return { trialRunning: true, daysLeft: TRIAL_DAYS, firstCharge: d };
  }
  if (!billing) return null;
  const trialEnd = new Date(billing.trial_ends_at);
  if (now < trialEnd) {
    return { trialRunning: true, daysLeft: billing.days_left_in_trial, firstCharge: trialEnd };
  }
  const d = new Date(now);
  d.setUTCDate(d.getUTCDate() + 1);
  return { trialRunning: false, daysLeft: 0, firstCharge: d };
}

/** "5 dias grátis", "1 dia grátis", "último dia grátis". */
export function freeDaysPhrase(daysLeft: number): string {
  if (daysLeft <= 0) return "último dia grátis";
  return `${daysLeft} ${daysLeft === 1 ? "dia grátis" : "dias grátis"}`;
}
