import { api } from "@/lib/http/client";

export type Faq = {
  id: string;
  question: string;
  answer: string;
  procedure_id: string | null;
  position: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type FaqInput = {
  question: string;
  answer: string;
  procedure_id?: string | null;
  position?: number;
  is_active?: boolean;
};

export type ReceivedQuestion = {
  id: string;
  text: string;
  origin: string | null;
  created_at: string;
  /** O que a IA fez (DEC-08); null = IA desligada quando a dúvida chegou. */
  status?: string | null;
  answer?: string | null;
};

export const assistantApi = {
  listFaqs: () => api.get<Faq[]>("/assistant/faqs"),
  createFaq: (input: FaqInput) => api.post<Faq>("/assistant/faqs", input),
  updateFaq: (id: string, input: Partial<FaqInput>) => api.put<Faq>(`/assistant/faqs/${id}`, input),
  deleteFaq: (id: string) => api.del<void>(`/assistant/faqs/${id}`),
  listQuestions: () => api.get<ReceivedQuestion[]>("/assistant/questions"),
};
