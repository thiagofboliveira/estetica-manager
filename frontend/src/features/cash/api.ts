import { api } from "@/lib/http/client";

export type MethodTotals = {
  payment_method: string;
  count: number;
  gross: string;
  fee: string;
  net: string;
  on_the_day: boolean;
};

export type CashDay = {
  date: string;
  sales_count: number;
  by_method: MethodTotals[];
  gross_total: string;
  fee_total: string;
  net_total: string;
  /** Previsão (I7): o que DEVE ter entrado no dia. O sistema não lê o extrato do banco. */
  received_on_the_day: string;
  to_receive: string;
  net_profit_total: string;
  voided_count: number;
  voided_gross: string;
  expenses_total: string;
  expenses_count: number;
  /** Previsão (I7): entra no dia menos as despesas do dia. Não é saldo do banco. */
  expected_balance: string;
  has_any_sale_ever: boolean;
};

export const cashApi = {
  getDay: (date?: string) => api.get<CashDay>(`/cash/day${date ? `?date=${date}` : ""}`),
};
