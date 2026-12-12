import { useEffect, useState } from "react";
import { Link, useSearchParams, useLocation } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { useProcedures } from "@/features/procedures/hooks";
import { usePatient, usePatients } from "@/features/patients/hooks";
import { formatBRL } from "@/lib/money/format";
import { money } from "@/lib/money/money";
import { ApiError } from "@/lib/http/client";
import { toast } from "@/ui/ToastContext";
import { PatientPicker } from "./PatientPicker";
import styles from "./SaleForm.module.css";
import { useCreateSale } from "./hooks";
import { SoldOnField } from "./SoldOnField";
import { soldOnPayload } from "./soldOn";
import { useScheduleSession } from "@/features/agenda/hooks";
import { PostSaleRebookingPrompt } from "./PostSaleRebookingPrompt";
import { SplitPaymentFields } from "./SplitPaymentFields";
import { buildPayments, EMPTY_SPLIT, validateSplit, type SplitState } from "./splitPayment";
import { SaleReceiptActions } from "./SaleReceiptActions";
import type { Patient } from "@/features/patients/api";
import type { Sale } from "./api";

const schema = z.object({
  patientId: z.string().min(1, "Selecione a paciente"),
  procedureId: z.string().min(1, "Selecione o procedimento"),
  paymentMethod: z.enum(["PIX", "DEBIT", "CREDIT", "CASH", "TRANSFER"]),
  installments: z.string(),
});

type FormValues = z.infer<typeof schema>;

/**
 * F-014, venda avulsa. Integrado com POST /sales real (T-015) — o
 * lucro exibido na confirmação vem da resposta da API, nunca é
 * recalculado no cliente (ENGENHARIA.md invariante). Idempotency-Key
 * nasce ao montar o form (useCreateSale) e cobre F-014a.
 * F-019a: suporte à conversão de booking via booking_id.
 */
export function SaleForm() {
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const bookingId = searchParams.get("booking_id");
  const patientIdParam = searchParams.get("patient_id");
  const procedureIdParam = searchParams.get("procedure_id");
  // O nome vem no state da navegação, não na URL (dado pessoal no histórico e nos logs).
  const patientNameParam = (location.state as { patientName?: string } | null)?.patientName ?? null;
  // "Concluir e cobrar": a reserva já passou, então registrar a venda também conclui o atendimento.
  const completeAfterSale = searchParams.get("complete") === "1";

  const preloadedPatientQuery = usePatient(patientIdParam || "");
  const searchPatientsQuery = usePatients(!patientIdParam && patientNameParam ? patientNameParam : "");

  const proceduresQuery = useProcedures();
  const createSale = useCreateSale();
  const scheduleSession = useScheduleSession();
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null);
  const [confirmedSale, setConfirmedSale] = useState<Sale | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);
  const [soldOn, setSoldOn] = useState<string | null>(null);
  const [split, setSplit] = useState<SplitState>(EMPTY_SPLIT);

  const {
    register,
    watch,
    setValue,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      patientId: patientIdParam || "",
      procedureId: procedureIdParam || "",
      paymentMethod: "PIX",
      installments: "1",
    },
  });

  useEffect(() => {
    if (preloadedPatientQuery.data && !selectedPatient) {
      setSelectedPatient(preloadedPatientQuery.data);
      setValue("patientId", preloadedPatientQuery.data.id, { shouldValidate: true });
    } else if (!patientIdParam && patientNameParam && searchPatientsQuery.data && !selectedPatient) {
      const match = searchPatientsQuery.data.find(
        (p) => p.name.trim().toLowerCase() === patientNameParam.trim().toLowerCase()
      );
      if (match) {
        setSelectedPatient(match);
        setValue("patientId", match.id, { shouldValidate: true });
      }
    }
  }, [preloadedPatientQuery.data, patientIdParam, patientNameParam, searchPatientsQuery.data, selectedPatient, setValue]);

  useEffect(() => {
    if (procedureIdParam && proceduresQuery.data) {
      const exists = proceduresQuery.data.some((p) => p.id === procedureIdParam);
      if (exists) {
        setValue("procedureId", procedureIdParam, { shouldValidate: true });
      }
    }
  }, [procedureIdParam, proceduresQuery.data, setValue]);

  const procedureId = watch("procedureId");
  const paymentMethod = watch("paymentMethod");
  const priceOfSelected = proceduresQuery.data?.find((p) => p.id === procedureId)?.price;
  const saleTotal = priceOfSelected ? money(priceOfSelected) : null;

  const submit = handleSubmit(
    async (values) => {
      setServerError(null);
      const splitParts = buildPayments(split, saleTotal);
      if (split.enabled && !splitParts) {
        setServerError(validateSplit(split, saleTotal) ?? "Confira a divisão do pagamento.");
        return;
      }
      try {
        const sale = await createSale.mutateAsync({
          patient_id: values.patientId,
          type: "SINGLE",
          items: [{ procedure_id: values.procedureId, quantity: 1 }],
          discount_amount: "0.00",
          ...(splitParts
            ? { payments: splitParts }
            : {
                payment_method: values.paymentMethod,
                installments: values.paymentMethod === "CREDIT" ? Number(values.installments) : 1,
              }),
          booking_id: bookingId || null,
          sold_on: soldOnPayload(soldOn),
        });
        setConfirmedSale(sale);
        const sessionId = sale.sessions?.[0]?.id;
        if (completeAfterSale && sessionId) {
          try {
            await scheduleSession.mutateAsync({ id: sessionId, payload: { status: "COMPLETED" } });
            toast.success("Atendimento concluído e venda registrada!");
          } catch {
            // A venda já existe; o atendimento fica em "sem desfecho" na agenda.
            toast.error("Venda registrada, mas não consegui concluir o atendimento. Conclua pela agenda.");
          }
        } else {
          toast.success("Venda registrada com sucesso!");
        }
      } catch (e) {
        setServerError(e instanceof ApiError ? e.message : "Não consegui registrar a venda. Tenta de novo?");
      }
    },
    () => {
      toast.show("Por favor, selecione a paciente e o procedimento antes de confirmar.", "error");
    }
  );

  if (confirmedSale) {
    return (
      <div className="sale-confirm" role="status" style={{ padding: "24px", backgroundColor: "#faf8f5", borderRadius: "12px", border: "1px solid #e7e1d8" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2 style={{ margin: 0, color: "#2a2622" }}>Venda registrada com sucesso!</h2>
          <span className="badge badge--success" style={{ backgroundColor: "#eef3ef", color: "#2c4335", padding: "6px 12px", borderRadius: "20px", fontWeight: "600" }}>
            🟢 Lucro Realizado
          </span>
        </div>
        {selectedPatient && (
          <p style={{ fontSize: "15px", color: "#4a443d", marginBottom: "8px" }}>
            <strong>Paciente:</strong> {selectedPatient.name}
          </p>
        )}
        <p style={{ fontSize: "15px", color: "#4a443d", marginBottom: "8px" }}>
          <strong>Valor Total:</strong> {formatBRL(money(confirmedSale.gross_amount))}
        </p>
        <p style={{ fontSize: "16px", color: "#3b5846", marginBottom: "20px" }}>
          <strong>Lucro Líquido:</strong> {formatBRL(money(confirmedSale.net_profit))}
        </p>

        <SaleReceiptActions saleId={confirmedSale.id} />

        {selectedPatient && (
          <PostSaleRebookingPrompt
            patient={selectedPatient}
            procedureName={
              proceduresQuery.data?.find(
                (p) => p.id === confirmedSale.items[0]?.procedure_id || p.id === procedureId
              )?.name ?? "Procedimento"
            }
            returnIntervalDays={
              proceduresQuery.data?.find(
                (p) => p.id === confirmedSale.items[0]?.procedure_id || p.id === procedureId
              )?.return_interval_days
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
              setValue("procedureId", "");
            }}
          >
            + Registrar outra venda
          </button>
          <Link to="/agenda" className="button button--secondary tap-target">
            📅 Ver na Agenda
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

      <div className={styles.section}>
        <span className={styles.label}>Procedimento *</span>
        <AsyncBoundary
          query={proceduresQuery}
          skeleton={<p>Carregando…</p>}
          empty={<p>Nenhum procedimento cadastrado.</p>}
        >
          {(procedures) => {
            const selectedProcedure = procedures.find((p) => p.id === procedureId);
            return (
              <>
                <select
                  aria-label="Procedimento"
                  value={procedureId}
                  onChange={(e) => setValue("procedureId", e.target.value, { shouldValidate: true })}
                >
                  <option value="">Selecione um procedimento…</option>
                  {procedures.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} — {formatBRL(money(p.price))}
                    </option>
                  ))}
                </select>
                {selectedProcedure && (
                  <p className="sale-form__procedure-price" style={{ marginTop: "6px", fontWeight: "600", color: "#2c4335" }}>
                    Valor: {formatBRL(money(selectedProcedure.price))}
                  </p>
                )}
              </>
            );
          }}
        </AsyncBoundary>
        {errors.procedureId && (
          <span role="alert" className={styles.error}>
            {errors.procedureId.message}
          </span>
        )}
      </div>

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

      <SplitPaymentFields state={split} onChange={setSplit} total={saleTotal} />

      <SoldOnField value={soldOn} onChange={setSoldOn} />

      {serverError && (
        <p role="alert" className={styles.error}>
          {serverError}
        </p>
      )}

      <button type="submit" disabled={isSubmitting || createSale.isPending} className={`button tap-target ${styles.submit}`}>
        {createSale.isPending ? "Confirmando…" : "Confirmar venda"}
      </button>

      <p className="sale-form__package-link">
        Vendendo um pacote (várias sessões)? <Link to="/vendas/nova-pacote">Ir para venda de pacote</Link>
      </p>
    </form>
  );
}
