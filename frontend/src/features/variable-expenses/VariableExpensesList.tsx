import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ApiError } from "@/lib/http/client";
import { formatBRL } from "@/lib/money/format";
import { money, ZERO, type Money } from "@/lib/money/money";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { CurrencyInput } from "@/ui/CurrencyInput";
import { EmptyState } from "@/ui/EmptyState";
import { confirmDialog } from "@/ui/confirmDialog";
import { toast } from "@/ui/ToastContext";
import { formatIsoDate, formatLocalDate } from "@/lib/format/date";
import { shiftMonth } from "./shiftMonth";
import { useCreateVariableExpense, useDeleteVariableExpense, useVariableExpenses } from "./hooks";

const schema = z.object({
  spent_on: z.string().min(1, "Informe o dia"),
  amount: z.string().refine((v) => Number(v) > 0, "Valor deve ser maior que zero"),
  label: z.string().trim().min(1, "Diga o que foi"),
  category: z.string().optional(),
});
type FormValues = z.infer<typeof schema>;

function monthLabel(month: string) {
  const [y, m] = month.split("-").map(Number);
  const label = new Date(y, m - 1, 1).toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
  return label.charAt(0).toUpperCase() + label.slice(1);
}

/** Gastos pontuais (material, tráfego pago, transporte): entram como "saída" no caixa do dia. */
export function VariableExpensesList() {
  const today = formatLocalDate(new Date());
  const [month, setMonth] = useState(today.slice(0, 7));
  const query = useVariableExpenses(month);
  const create = useCreateVariableExpense();
  const remove = useDeleteVariableExpense();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { spent_on: today, amount: ZERO, label: "", category: "" },
  });

  const submit = handleSubmit(async (values) => {
    setServerError(null);
    try {
      await create.mutateAsync({
        spent_on: values.spent_on,
        amount: values.amount,
        label: values.label.trim(),
        category: values.category?.trim() || null,
      });
      toast.success("Despesa registrada.");
      reset({ spent_on: values.spent_on, amount: ZERO, label: "", category: values.category ?? "" });
      if (values.spent_on.slice(0, 7) !== month) setMonth(values.spent_on.slice(0, 7));
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : "Não foi possível registrar a despesa.");
    }
  });

  async function handleRemove(id: string, label: string) {
    if (!(await confirmDialog(`Excluir a despesa "${label}"? Ela sai do caixa do dia.`))) return;
    try {
      await remove.mutateAsync(id);
    } catch {
      toast.error("Não foi possível excluir a despesa.");
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div>
        <h2 style={{ margin: 0 }}>Despesas do dia a dia</h2>
        <p style={{ margin: "4px 0 0", fontSize: 13.5, color: "var(--text-muted)" }}>
          Gastos pontuais, como material, tráfego pago e transporte. Entram como <strong>saída</strong> no caixa do
          dia. Contas recorrentes ficam em "Fixas".
        </p>
      </div>

      <form onSubmit={submit} className="form" style={{ gap: 12 }}>
        <div className="form__row">
          <label className="form__field">
            <span>Dia *</span>
            <input {...register("spent_on")} type="date" max={today} />
            {errors.spent_on && (
              <span role="alert" className="form__error">
                {errors.spent_on.message}
              </span>
            )}
          </label>
          <label className="form__field">
            <span>Valor *</span>
            <Controller
              control={control}
              name="amount"
              render={({ field }) => (
                <CurrencyInput value={field.value as Money} onChange={(v) => field.onChange(v)} aria-label="Valor da despesa" />
              )}
            />
            {errors.amount && (
              <span role="alert" className="form__error">
                {errors.amount.message}
              </span>
            )}
          </label>
        </div>
        <div className="form__row">
          <label className="form__field">
            <span>O que foi *</span>
            <input {...register("label")} placeholder="ex: Luvas e máscaras, Impulsionamento" autoComplete="off" />
            {errors.label && (
              <span role="alert" className="form__error">
                {errors.label.message}
              </span>
            )}
          </label>
          <label className="form__field">
            <span>Categoria (opcional)</span>
            <input {...register("category")} placeholder="ex: Material, Marketing" autoComplete="off" />
          </label>
        </div>
        {serverError && (
          <p role="alert" className="form__error">
            {serverError}
          </p>
        )}
        <div>
          <button type="submit" className="button tap-target" disabled={isSubmitting}>
            {isSubmitting ? "Salvando…" : "Registrar despesa"}
          </button>
        </div>
      </form>

      <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <button type="button" className="button button--ghost tap-target" onClick={() => setMonth(shiftMonth(month, -1))}>
          ← Mês anterior
        </button>
        <strong>{monthLabel(month)}</strong>
        <button
          type="button"
          className="button button--ghost tap-target"
          disabled={month >= today.slice(0, 7)}
          onClick={() => setMonth(shiftMonth(month, 1))}
        >
          Próximo mês →
        </button>
      </div>

      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando despesas…</p>}
        empty={
          <EmptyState
            tone="filtered"
            title="Nenhuma despesa neste mês"
            body="Registre o que você gastou para ver as saídas no caixa do dia."
          />
        }
        isEmpty={(d) => d.count === 0}
      >
        {(d) => (
          <>
            <p style={{ margin: 0 }}>
              Total do mês: <strong>{formatBRL(money(d.total))}</strong> em {d.count} despesa{d.count === 1 ? "" : "s"}.
            </p>
            <ul className="list">
              {d.items.map((e) => (
                <li key={e.id} className="list__item" style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
                  <div style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
                    <span className="list__item-title">{e.label}</span>
                    <span className="list__item-note">
                      {formatIsoDate(e.spent_on)}
                      {e.category ? ` · ${e.category}` : ""}
                    </span>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <span className="list__item-amount">{formatBRL(money(e.amount))}</span>
                    <button type="button" className="button--text tap-target" onClick={() => void handleRemove(e.id, e.label)}>
                      Excluir
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </>
        )}
      </AsyncBoundary>
    </div>
  );
}
