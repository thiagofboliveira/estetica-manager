import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CACHE } from "@/lib/query/client";
import { assistantApi, type FaqInput } from "./api";

const FAQS_KEY = ["assistant", "faqs"] as const;
const QUESTIONS_KEY = ["assistant", "questions"] as const;

export function useFaqs() {
  return useQuery({ queryKey: FAQS_KEY, queryFn: assistantApi.listFaqs, ...CACHE.CATALOG });
}

export function useReceivedQuestions() {
  return useQuery({ queryKey: QUESTIONS_KEY, queryFn: assistantApi.listQuestions, staleTime: 30_000 });
}

/** Dúvida frequente muda o que o link público mostra: invalida os dois. */
function useInvalidateFaqs() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: FAQS_KEY });
    qc.invalidateQueries({ queryKey: ["public-agenda"] });
  };
}

export function useSaveFaq() {
  const invalidate = useInvalidateFaqs();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: FaqInput }) =>
      id ? assistantApi.updateFaq(id, input) : assistantApi.createFaq(input),
    onSuccess: invalidate,
  });
}

export function useToggleFaq() {
  const invalidate = useInvalidateFaqs();
  return useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      assistantApi.updateFaq(id, { is_active }),
    onSuccess: invalidate,
  });
}

export function useDeleteFaq() {
  const invalidate = useInvalidateFaqs();
  return useMutation({ mutationFn: (id: string) => assistantApi.deleteFaq(id), onSuccess: invalidate });
}
