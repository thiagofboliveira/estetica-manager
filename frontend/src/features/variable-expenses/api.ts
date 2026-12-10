import { api } from "@/lib/http/client";

export type VariableExpense = {
  id: string;
  spent_on: string; // "YYYY-MM-DD"
  amount: string;
  label: string;
  category: string | null;
  created_at: string;
};

export type VariableExpenseList = {
  month: string; // "YYYY-MM"
  total: string;
  count: number;
  items: VariableExpense[];
};

export const variableExpensesApi = {
  list: (month: string) => api.get<VariableExpenseList>(`/variable-expenses?month=${month}`),
  create: (payload: { spent_on: string; amount: string; label: string; category: string | null }) =>
    api.post<VariableExpense>("/variable-expenses", payload),
  remove: (id: string) => api.del<void>(`/variable-expenses/${id}`),
};
