import { api } from "@/lib/http/client";

export type SaleType = "SINGLE" | "PACKAGE";
export type PaymentMethod = "PIX" | "DEBIT" | "CREDIT" | "CASH" | "TRANSFER";
export type SaleStatus = "ACTIVE" | "REFUNDED";
export type SplitBase = "GROSS" | "NET_OF_FEE";
export type FeePayer = "PROFESSIONAL" | "CLINIC" | "SPLIT_PRO_RATA";

export type SaleItemCreate = {
  procedure_id: string;
  quantity: number;
};

export type SaleCreateInput = {
  patient_id: string;
  type: SaleType;
  items: SaleItemCreate[];
  discount_amount: string;
  /** Forma única; ausente quando `payments` (pagamento dividido) é enviado. */
  payment_method?: PaymentMethod;
  installments?: number;
  /** RV-02: duas formas de pagamento; os valores somam o valor da venda. */
  payments?: { payment_method: PaymentMethod; installments: number; amount: string }[];
  notes?: string | null;
  booking_id?: string | null;
  /** RV-03: "YYYY-MM-DD" quando a venda foi em outro dia; ausente = hoje. */
  sold_on?: string;
};

export type SaleItemOut = {
  id: string;
  procedure_id: string;
  quantity: number;
  unit_price: string;
  unit_cost_estimated: string;
  return_interval_applied: number | null;
  discount_allocated: string;
};

export type SessionOut = {
  id: string;
  sale_item_id: string;
  sequence_number: number;
  scheduled_at: string | null;
  status: string;
  modality: string;
};

export type Sale = {
  id: string;
  patient_id: string;
  type: SaleType;
  sold_at: string;
  status: SaleStatus;

  payment_method: PaymentMethod;
  installments: number;

  items_total: string;
  discount_amount: string;
  gross_amount: string;

  split_applied: string;
  split_base_applied: SplitBase;
  fee_payer_applied: FeePayer;
  fee_applied: string;
  fee_amount_applied: string;

  cost_provisioned: string;
  cost_realized: string;

  net_profit: string;
  margin: string | null;
  expected_receipt_date: string | null;

  notes: string | null;
  created_at: string;
  updated_at: string;

  items: SaleItemOut[];
  sessions: SessionOut[];
  /** Só em venda dividida: uma linha por forma de pagamento. */
  payments?: { payment_method: PaymentMethod; installments: number; amount: string; fee_amount: string }[];
};

export type SaleSimulationInput = {
  procedure_id?: string | null;
  price?: string | null;
  estimated_cost?: string | null;
  payment_method?: PaymentMethod;
  installments?: number;
  discount_amount?: string;
  /** Só do simulador: alíquota sobre o faturamento, ex. "6" = 6%. */
  tax_rate_percent?: string;
};

export type SaleSimulationOut = {
  price: string;
  estimated_cost: string;
  discount_amount: string;
  gross_amount: string;
  fee_rate: string;
  fee_amount: string;
  cost_provisioned: string;
  net_profit: string;
  margin: string | null;
  is_negative_margin: boolean;
  negative_margin_alert: string | null;
  /** ESTIMATIVAS do simulador: nunca entram no lucro real de uma venda. */
  tax_amount?: string | null;
  hour_cost?: string | null;
  duration_minutes?: number | null;
  duration_is_default?: boolean;
  time_cost?: string | null;
  profit_after_estimates?: string | null;
  estimates_note?: string | null;
};

export const salesApi = {
  create: (payload: SaleCreateInput, idempotencyKey: string) =>
    api.post<Sale>("/sales", payload, { headers: { "Idempotency-Key": idempotencyKey } }),
  get: (id: string) => api.get<Sale>(`/sales/${id}`),
  simulate: (payload: SaleSimulationInput) =>
    api.post<SaleSimulationOut>("/sales/simulate", payload),
};

