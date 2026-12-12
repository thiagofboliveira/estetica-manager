import { CurrencyInput } from "@/ui/CurrencyInput";
import { formatBRL } from "@/lib/money/format";
import type { Money } from "@/lib/money/money";
import type { PaymentMethod } from "./api";
import { splitRemainder, validateSplit, type SplitState } from "./splitPayment";
import styles from "./SplitPaymentFields.module.css";

const METHODS: { value: PaymentMethod; label: string }[] = [
  { value: "PIX", label: "Pix" },
  { value: "DEBIT", label: "Débito" },
  { value: "CREDIT", label: "Crédito" },
  { value: "CASH", label: "Dinheiro" },
  { value: "TRANSFER", label: "Transferência" },
];

type Props = {
  state: SplitState;
  onChange: (next: SplitState) => void;
  /** Valor da venda (já com desconto) a dividir; `null` enquanto não há procedimento. */
  total: Money | null;
};

/** RV-02: "Dividir o pagamento" — a primeira forma tem valor digitado, a segunda leva o resto. */
export function SplitPaymentFields({ state, onChange, total }: Props) {
  const rest = splitRemainder(total, state.amountA);
  const error = state.enabled && state.amountA !== "" ? validateSplit(state, total) : null;
  const set = (patch: Partial<SplitState>) => onChange({ ...state, ...patch });

  return (
    <div className={styles.wrap}>
      <label className={styles.toggle}>
        <input type="checkbox" checked={state.enabled} onChange={(e) => set({ enabled: e.target.checked })} /> Dividir o
        pagamento em duas formas
      </label>

      {state.enabled && (
        <div className={styles.parts}>
          <div className={styles.part}>
            <select
              aria-label="Primeira forma de pagamento"
              value={state.methodA}
              onChange={(e) => set({ methodA: e.target.value as PaymentMethod })}
            >
              {METHODS.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </select>
            <CurrencyInput
              value={state.amountA}
              onChange={(v) => set({ amountA: v })}
              aria-label="Valor da primeira forma"
            />
            {state.methodA === "CREDIT" && (
              <input
                type="number"
                min={1}
                max={12}
                aria-label="Parcelas da primeira forma"
                value={state.installmentsA}
                onChange={(e) => set({ installmentsA: e.target.value })}
              />
            )}
          </div>
          <div className={styles.part}>
            <select
              aria-label="Segunda forma de pagamento"
              value={state.methodB}
              onChange={(e) => set({ methodB: e.target.value as PaymentMethod })}
            >
              {METHODS.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </select>
            <output className={styles.rest} aria-label="Valor da segunda forma">
              {rest ? formatBRL(rest) : "—"}
            </output>
            {state.methodB === "CREDIT" && (
              <input
                type="number"
                min={1}
                max={12}
                aria-label="Parcelas da segunda forma"
                value={state.installmentsB}
                onChange={(e) => set({ installmentsB: e.target.value })}
              />
            )}
          </div>
          <p className={styles.hint}>A segunda forma recebe o que sobra do valor da venda.</p>
          {error && (
            <span role="alert" className={styles.error}>
              {error}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
