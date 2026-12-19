import { api } from "@/lib/http/client";

export type EvaluationFieldType = "text" | "long_text" | "select" | "multi_select" | "yes_no";

export interface EvaluationQuestion {
  id: string;
  section: string;
  title: string;
  description: string | null;
  field_type: EvaluationFieldType;
  options: string[] | null;
  is_required: boolean;
  order_index: number;
  is_active: boolean;
}

/** Texto, "yes"/"no", uma opção, ou várias opções (multi_select). */
export type AnswerValue = string | string[];

export interface EvaluationAnswer {
  question_id: string;
  section: string;
  title: string;
  field_type: EvaluationFieldType;
  value: AnswerValue;
}

export interface Evaluation {
  id: string;
  patient_id: string;
  evaluated_at: string;
  answers: EvaluationAnswer[];
  created_at: string;
}

export interface QuestionPayload {
  section: string;
  title: string;
  description?: string | null;
  field_type: EvaluationFieldType;
  options?: string[] | null;
  is_required?: boolean;
  order_index?: number;
}

export const FIELD_TYPE_LABEL: Record<EvaluationFieldType, string> = {
  text: "Texto curto",
  long_text: "Texto longo",
  select: "Escolha uma opção",
  multi_select: "Marcar várias opções",
  yes_no: "Sim ou não",
};

export const evaluationsApi = {
  getForm: (includeInactive = false) =>
    api.get<{ questions: EvaluationQuestion[] }>(
      `/evaluations/form${includeInactive ? "?include_inactive=true" : ""}`,
    ),
  createQuestion: (payload: QuestionPayload) =>
    api.post<EvaluationQuestion>("/evaluations/questions", payload),
  updateQuestion: (id: string, payload: Partial<QuestionPayload> & { is_active?: boolean }) =>
    api.put<EvaluationQuestion>(`/evaluations/questions/${id}`, payload),
  deleteQuestion: (id: string) => api.del<void>(`/evaluations/questions/${id}`),
  reorderQuestions: (items: { id: string; order_index: number }[]) =>
    api.post<void>("/evaluations/questions/reorder", { items }),

  listForPatient: (patientId: string) =>
    api.get<Evaluation[]>(`/evaluations/patient/${patientId}`),
  create: (payload: {
    patient_id: string;
    evaluated_at?: string;
    answers: Record<string, AnswerValue>;
  }) => api.post<Evaluation>("/evaluations", payload),
  update: (id: string, payload: { evaluated_at?: string; answers?: Record<string, AnswerValue> }) =>
    api.put<Evaluation>(`/evaluations/${id}`, payload),
  remove: (id: string) => api.del<void>(`/evaluations/${id}`),
};
