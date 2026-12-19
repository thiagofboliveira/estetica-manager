import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { evaluationsApi, type AnswerValue, type QuestionPayload } from "./api";

export const EVALUATION_KEYS = {
  form: (includeInactive: boolean) => ["evaluations", "form", includeInactive] as const,
  formAll: ["evaluations", "form"] as const,
  patient: (patientId: string) => ["evaluations", "patient", patientId] as const,
};

export function useEvaluationForm(includeInactive = false) {
  return useQuery({
    queryKey: EVALUATION_KEYS.form(includeInactive),
    queryFn: () => evaluationsApi.getForm(includeInactive),
    select: (data) => data.questions,
  });
}

export function useEvaluationQuestionMutations() {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: EVALUATION_KEYS.formAll });
  return {
    create: useMutation({
      mutationFn: (payload: QuestionPayload) => evaluationsApi.createQuestion(payload),
      onSuccess: refresh,
    }),
    update: useMutation({
      mutationFn: (v: { id: string; payload: Partial<QuestionPayload> & { is_active?: boolean } }) =>
        evaluationsApi.updateQuestion(v.id, v.payload),
      onSuccess: refresh,
    }),
    remove: useMutation({
      mutationFn: (id: string) => evaluationsApi.deleteQuestion(id),
      onSuccess: refresh,
    }),
    reorder: useMutation({
      mutationFn: (items: { id: string; order_index: number }[]) =>
        evaluationsApi.reorderQuestions(items),
      onSuccess: refresh,
    }),
  };
}

export function usePatientEvaluations(patientId: string) {
  return useQuery({
    queryKey: EVALUATION_KEYS.patient(patientId),
    queryFn: () => evaluationsApi.listForPatient(patientId),
  });
}

export function useEvaluationMutations(patientId: string) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: EVALUATION_KEYS.patient(patientId) });
  return {
    create: useMutation({
      mutationFn: (v: { evaluated_at?: string; answers: Record<string, AnswerValue> }) =>
        evaluationsApi.create({ patient_id: patientId, ...v }),
      onSuccess: refresh,
    }),
    update: useMutation({
      mutationFn: (v: {
        id: string;
        evaluated_at?: string;
        answers?: Record<string, AnswerValue>;
      }) => evaluationsApi.update(v.id, { evaluated_at: v.evaluated_at, answers: v.answers }),
      onSuccess: refresh,
    }),
    remove: useMutation({
      mutationFn: (id: string) => evaluationsApi.remove(id),
      onSuccess: refresh,
    }),
  };
}
