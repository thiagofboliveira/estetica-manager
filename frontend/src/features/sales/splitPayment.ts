import { cmp, isZero, sub, tryMoney, type Money } from "@/lib/money/money";
import type { PaymentMethod } from "./api";

/** RV-02: pagamento dividido em duas formas. A primeira tem o valor digitado; a segunda é o resto. */
export type SplitState = {
  enabled: boolean;
  methodA: PaymentMethod;
  /** Valor digitado da primeira forma (Money como texto; vazio enquanto não digitou). */
  amountA: Money | "";
  installmentsA: string;
  methodB: PaymentMethod;
  installmentsB: string;
};

export const EMPTY_SPLIT: SplitState = {
  enabled: false,
  methodA: "PIX",
  amountA: "",
  installmentsA: "1",
  methodB: "CREDIT",
  installmentsB: "1",
};

export type PaymentPartInput = { payment_method: PaymentMethod; installments: number; amount: Money };

function installmentsOf(method: PaymentMethod, raw: string): number {
  if (method !== "CREDIT") return 1;
  const n = Math.floor(Number(raw));
  return Number.isFinite(n) && n >= 1 ? Math.min(n, 24) : 1;
}

/** O que sobra do total depois da primeira forma. Nunca negativo: `null` se a conta não fecha. */
export function splitRemainder(total: Money | null, amountA: Money | ""): Money | null {
  if (!total) return null;
  const a = tryMoney(amountA);
  if (!a) return null;
  const rest = sub(total, a);
  return cmp(rest, tryMoney("0.00")!) > 0 ? rest : null;
}

/** Mensagem de erro (em português) ou `null` se a divisão está pronta para enviar. */
export function validateSplit(state: SplitState, total: Money | null): string | null {
  if (!total || isZero(total)) return "Escolha o procedimento antes de dividir o pagamento.";
  const a = tryMoney(state.amountA);
  if (!a || isZero(a)) return "Digite quanto será pago na primeira forma.";
  if (state.methodA === state.methodB) return "Escolha duas formas de pagamento diferentes.";
  if (cmp(a, total) >= 0) return "A primeira forma precisa ser menor que o total da venda.";
  return null;
}

/** As duas partes a enviar à API, ou `null` quando a divisão não está ligada ou não é válida. */
export function buildPayments(state: SplitState, total: Money | null): PaymentPartInput[] | null {
  if (!state.enabled || validateSplit(state, total) !== null) return null;
  const rest = splitRemainder(total, state.amountA);
  if (!rest) return null;
  return [
    {
      payment_method: state.methodA,
      installments: installmentsOf(state.methodA, state.installmentsA),
      amount: tryMoney(state.amountA)!,
    },
    { payment_method: state.methodB, installments: installmentsOf(state.methodB, state.installmentsB), amount: rest },
  ];
}
