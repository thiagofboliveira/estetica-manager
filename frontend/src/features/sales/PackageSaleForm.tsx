import { useEffect, useMemo, useState } from "react";
import { Controller, useFieldArray, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { CurrencyInput } from "@/ui/CurrencyInput";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { useProcedures } from "@/features/procedures/hooks";
import { formatBRL } from "@/lib/money/format";
import { ApiError } from "@/lib/http/client";
import { ZERO, money, mulQty, sub, sum, type Money } from "@/lib/money/money";
import { toast } from "@/ui/ToastContext";
import { PatientPicker } from "./PatientPicker";
import styles from "./SaleForm.module.css";
import { useCreateSale } from "./hooks";
import { SoldOnField } from "./SoldOnField";
import { soldOnPayload } from "./soldOn";
import { PostSaleRebookingPrompt } from "./PostSaleRebookingPrompt";
import { SplitPaymentFields } from "./SplitPaymentFields";
import { buildPayments, EMPTY_SPLIT, validateSplit, type SplitState } from "./splitPayment";
import { SaleReceiptActions } from "./SaleReceiptActions";
import type { Patient } from "@/features/patients/api";
import type { Procedure } from "@/features/procedures/api";
import type { Sale } from "./api";

import { Link, useSearchParams, useLocation } from "react-router-dom";
import { usePatient, usePatients } from "@/features/patients/hooks";

const lineSchema = z.object({
  procedureId: z.string().min(1, "Selecione o procedimento"),
  procedureName: z.string(),
  unitPrice: z.string(),
  quantity: z.string().refine((v) => Number(v) > 0, "Quantidade deve ser maior que zero"),
});

const schema = z
  .object({
    patientId: z.string().min(1, "Selecione a paciente"),
    lines: z.array(lineSchema).min(1, "Adicione pelo menos um item"),
    discount: z.string(),
    paymentMethod: z.enum(["PIX", "DEBIT", "CREDIT", "CASH", "TRANSFER"]),
    installments: z.string(),
  })
  .refine(
    (data) => {
      try {
        const validLines = data.lines.filter((l) => l.procedureId);
        if (!validLines.length) return true;
        const lineTotals = validLines.map((l) =>
          mulQty(money(l.unitPrice || ZERO), Number(l.quantity) || 0)
        );
        const itemsTotal = sum(lineTotals);
        const disc = money(data.discount || ZERO);
        return Number(disc) <= Number(itemsTotal);
      } catch {
        return true;
      }
    },
    {
      message: "O desconto não pode ser maior que o total dos itens",
      path: ["discount"],
    }
  );

type FormValues = z.infer<typeof schema>;

const emptyLine = { procedureId: "", procedureName: "", unitPrice: ZERO, quantity: "1" };

/**
 * F-014b, venda de pacote: múltiplos itens (procedimento + quantidade),
 * desconto único para a venda toda. Integrado com POST /sales real
 * (T-015) — o rateio do desconto por item e o lucro vêm da resposta da
 * API (discount_allocated, net_profit), nunca recalculados no cliente.
 * O preview antes de confirmar mostra só total/desconto/valor da venda
 * (soma simples, sem rateio) — não é uma alegação de lucro.
 */
export function PackageSaleForm() {
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const patientIdParam = searchParams.get("patient_id");
  const procedureIdParam = searchParams.get("procedure_id");
  // O nome vem no state da navegação, não na URL (dado pessoal no histórico e nos logs).
  const patientNameParam = (location.state as { patientName?: string } | null)?.patientName ?? null;

  const preloadedPatientQuery = usePatient(patientIdParam || "");
  const searchPatientsQuery = usePatients(!patientIdParam && patientNameParam ? patientNameParam : "");

  const proceduresQuery = useProcedures();
  const createSale = useCreateSale();
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null);
  const [confirmedSale, setConfirmedSale] = useState<Sale | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);
  const [soldOn, setSoldOn] = useState<string | null>(null);
  const [split, setSplit] = useState<SplitState>(EMPTY_SPLIT);

  const {
    register,
    control,
    watch,
    setValue,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      patientId: patientIdParam || "",
      lines: [emptyLine],
      discount: ZERO,
      paymentMethod: "PIX",
      installments: "1",
    },
  });

  useEffect(() => {
    if (preloadedPatientQuery.data && !selectedPatient) {
      setSelectedPatient(preloadedPatientQuery.data);
      setValue("patientId", preloadedPatientQuery.data.id);
    } else if (!patientIdParam && patientNameParam && searchPatientsQuery.data && !selectedPatient) {
      const match = searchPatientsQuery.data.find(
        (p) => p.name.trim().toLowerCase() === patientNameParam.trim().toLowerCase()
      );
      if (match) {
        setSelectedPatient(match);
        setValue("patientId", match.id);
      }
    }
  }, [preloadedPatientQuery.data, patientIdParam, patientNameParam, searchPatientsQuery.data, selectedPatient, setValue]);

  const { fields, append, remove } = useFieldArray({ control, name: "lines" });

  const lines = watch("lines");
  const discount = watch("discount");
  const paymentMethod = watch("paymentMethod");

  useEffect(() => {
    if (procedureIdParam && proceduresQuery.data && lines.length > 0 && !lines[0].procedureId) {
      const found = proceduresQuery.data.find((p) => p.id === procedureIdParam);
      if (found) {
        setValue("lines.0.procedureId", found.id);
        setValue("lines.0.procedureName", found.name);
        setValue("lines.0.unitPrice", found.price as Money);
      }
    }
  }, [procedureIdParam, proceduresQuery.data, lines, setValue]);

  function handlePickProcedure(index: number, procedure: Procedure) {
    setValue(`lines.${index}.procedureId`, procedure.id);
    setValue(`lines.${index}.procedureName`, procedure.name);
    setValue(`lines.${index}.unitPrice`, procedure.price as Money);
  }

  const preview = useMemo(() => {
    try {
      const validLines = lines.filter((l) => l.procedureId);
      if (!validLines.length) return null;
      const lineTotals = validLines.map((l) => mulQty(money(l.unitPrice || ZERO), Number(l.quantity) || 0));
      const itemsTotal = sum(lineTotals);
      const grossAmount = sub(itemsTotal, money(discount || ZERO));
      return { itemsTotal, grossAmount };
    } catch {
      return null;
    }
  }, [lines, discount]);

  const submit = handleSubmit(
    async (values) => {
      setServerError(null);
      const splitParts = buildPayments(split, preview?.grossAmount ?? null);
      if (split.enabled && !splitParts) {
        setServerError(validateSplit(split, preview?.grossAmount ?? null) ?? "Confira a divisão do pagamento.");
        return;
      }
      try {
        const sale = await createSale.mutateAsync({
          patient_id: values.patientId,
          type: "PACKAGE",
          items: values.lines.map((l) => ({ procedure_id: l.procedureId, quantity: Number(l.quantity) })),
          discount_amount: values.discount || ZERO,
          ...(splitParts
            ? { payments: splitParts }
            : {
                payment_method: values.paymentMethod,
                installments: values.paymentMethod === "CREDIT" ? Number(values.installments) : 1,
              }),
          sold_on: soldOnPayload(soldOn),
        });
        setConfirmedSale(sale);
        toast.success("Venda de pacote registrada com sucesso!");
      } catch (e) {
        setServerError(e instanceof ApiError ? e.message : "Não consegui registrar a venda. Tenta de novo?");
      }
    },
    () => {
      toast.show("Por favor, selecione a paciente e os procedimentos do pacote antes de confirmar.", "error");
    }
  );

  if (confirmedSale) {
    return (
      <div className="sale-confirm" role="status" style={{ padding: "24px", backgroundColor: "#faf8f5", borderRadius: "12px", border: "1px solid #e7e1d8" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2 style={{ margin: 0, color: "#2a2622" }}>Venda de pacote registrada com sucesso!</h2>
          <span className="badge badge--accent" style={{ backgroundColor: "#f6ecd5", color: "#8a5a14", padding: "6px 12px", borderRadius: "20px", fontWeight: "600" }} title="Sessões futuras ainda a serem realizadas">
            🟡 Lucro Provisório
          </span>
        </div>
        {selectedPatient && (
          <p style={{ fontSize: "15px", color: "#4a443d", marginBottom: "8px" }}>
            <strong>Paciente:</strong> {selectedPatient.name}
          </p>
        )}
        {confirmedSale.items.length > 1 && (
          <ul className="sale-form__line-discounts" style={{ margin: "12px 0", paddingLeft: "20px", color: "#5c554b" }}>
            {confirmedSale.items.map((item) => (
              <li key={item.id}>
                {lines.find((l) => l.procedureId === item.procedure_id)?.procedureName ?? item.procedure_id}
                : desconto rateado {formatBRL(money(item.discount_allocated))}
              </li>
            ))}
          </ul>
        )}
        <p style={{ fontSize: "15px", color: "#4a443d", marginBottom: "6px" }}>
          <strong>Total dos Itens:</strong> {formatBRL(money(confirmedSale.items_total))}
        </p>
        {Number(money(confirmedSale.discount_amount)) > 0 && (
          <p style={{ fontSize: "15px", color: "#b4473c", marginBottom: "6px" }}>
            <strong>Desconto Aplicado:</strong> -{formatBRL(money(confirmedSale.discount_amount))}
          </p>
        )}
        <p style={{ fontSize: "15px", color: "#4a443d", marginBottom: "6px" }}>
          <strong>Valor Final:</strong> {formatBRL(money(confirmedSale.gross_amount))}
        </p>
        <p style={{ fontSize: "16px", color: "#3b5846", marginBottom: "20px" }}>
          <strong>Lucro Líquido Provisório:</strong> {formatBRL(money(confirmedSale.net_profit))}
        </p>

        <SaleReceiptActions saleId={confirmedSale.id} />

        {selectedPatient && confirmedSale.items[0] && (
          <PostSaleRebookingPrompt
            patient={selectedPatient}
            procedureName={
              lines.find((l) => l.procedureId === confirmedSale.items[0]?.procedure_id)?.procedureName ?? "Pacote"
            }
            returnIntervalDays={
              proceduresQuery.data?.find((p) => p.id === confirmedSale.items[0]?.procedure_id)?.return_interval_days
            }
          />
        )}

        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", marginTop: "16px" }}>
          <button
            type="button"
            className="button tap-target"
            onClick={() => {
              setConfirmedSale(null);
              setSelectedPatient(null);
              setSoldOn(null);
              setSplit(EMPTY_SPLIT);
              setValue("patientId", "");
              setValue("lines", [emptyLine]);
              setValue("discount", ZERO);
            }}
          >
            + Registrar outro pacote
          </button>
          <Link to="/agenda" className="button button--secondary tap-target">
            📅 Agendar Sessões na Agenda
          </Link>
          <Link to="/dashboard" className="button button--secondary tap-target">
            📊 Ir para o Dashboard
          </Link>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={submit} noValidate className={styles.form}>
      <div className={styles.section}>
        <span className={styles.label}>Paciente *</span>
        <PatientPicker
          selected={selectedPatient}
          onSelect={(p) => {
            setSelectedPatient(p);
            setValue("patientId", p.id, { shouldValidate: true });
          }}
          onClear={() => {
            setSelectedPatient(null);
            setValue("patientId", "", { shouldValidate: true });
          }}
        />
        {errors.patientId && (
          <span role="alert" className={styles.error}>
            {errors.patientId.message}
          </span>
        )}
      </div>

      <fieldset className={styles.section}>
        <legend className={styles.label}>Itens do pacote</legend>
        <AsyncBoundary
          query={proceduresQuery}
          skeleton={<p>Carregando…</p>}
          empty={<p>Nenhum procedimento cadastrado.</p>}
        >
          {(procedures) => (
            <>
              {fields.map((field, index) => (
                <div key={field.id} className={styles.item}>
                  <select
                    aria-label={`Procedimento ${index + 1}`}
                    value={lines[index]?.procedureId ?? ""}
                    onChange={(e) => {
                      const proc = procedures.find((p) => p.id === e.target.value);
                      if (proc) handlePickProcedure(index, proc);
                    }}
                  >
                    <option value="">Selecione…</option>
                    {procedures.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>

                  <input
                    {...register(`lines.${index}.quantity`)}
                    type="number"
                    min={1}
                    aria-label="Quantidade"
                  />

                  <Controller
                    control={control}
                    name={`lines.${index}.unitPrice`}
                    render={({ field: f }) => (
                      <CurrencyInput
                        value={f.value as Money}
                        onChange={f.onChange}
                        aria-label={`Valor unitário do item ${index + 1}`}
                      />
                    )}
                  />

                  {fields.length > 1 && (
                    <button type="button" className="button button--secondary tap-target" onClick={() => remove(index)}>
                      Remover
                    </button>
                  )}
                  {errors.lines?.[index]?.procedureId && (
                    <span role="alert" className={styles.itemError}>{errors.lines[index]?.procedureId?.message}</span>
                  )}
                </div>
              ))}
              <button type="button" className={`button button--secondary tap-target ${styles.addItem}`} onClick={() => append(emptyLine)}>
                + Adicionar item
              </button>
            </>
          )}
        </AsyncBoundary>
      </fieldset>

      <label className={`${styles.section} ${styles.discount}`}>
        <span className={styles.label}>Desconto</span>
        <Controller
          control={control}
          name="discount"
          render={({ field }) => (
            <CurrencyInput value={field.value as Money} onChange={field.onChange} aria-label="Desconto" />
          )}
        />
      </label>

      {!split.enabled && (
      <fieldset className="form__field">
        <legend>Forma de pagamento</legend>
        <label>
          <input type="radio" value="PIX" {...register("paymentMethod")} /> Pix
        </label>
        <label>
          <input type="radio" value="DEBIT" {...register("paymentMethod")} /> Débito
        </label>
        <label>
          <input type="radio" value="CREDIT" {...register("paymentMethod")} /> Crédito
        </label>
        <label>
          <input type="radio" value="CASH" {...register("paymentMethod")} /> Dinheiro
        </label>
        <label>
          <input type="radio" value="TRANSFER" {...register("paymentMethod")} /> Transferência
        </label>
      </fieldset>
      )}

      {!split.enabled && paymentMethod === "CREDIT" && (
        <label className="form__field">
          <span>Parcelas</span>
          <input {...register("installments")} type="number" min={1} max={12} />
        </label>
      )}

      <SplitPaymentFields state={split} onChange={setSplit} total={preview?.grossAmount ?? null} />

      {preview && (
        <div className={styles.summary}>
          <p>Total dos itens: {formatBRL(preview.itemsTotal)}</p>
          <p className={styles.summaryTotal}>Valor da venda: {formatBRL(preview.grossAmount)}</p>
        </div>
      )}

      <SoldOnField value={soldOn} onChange={setSoldOn} />

      {serverError && (
        <p role="alert" className={styles.error}>
          {serverError}
        </p>
      )}

      <button type="submit" disabled={isSubmitting || createSale.isPending} className={`button tap-target ${styles.submit}`}>
        {createSale.isPending ? "Confirmando…" : "Confirmar venda"}
      </button>
    </form>
  );
}
