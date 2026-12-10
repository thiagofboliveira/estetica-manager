import type { AnamnesisQuestion } from "./api";

const YES = new Set(["yes", "true", "sim", "1"]);
const NO = new Set(["no", "false", "não", "nao", "0"]);

/** Resposta em português para exibir: yes/no viram Sim/Não; vazio vira "Não informado". */
export function formatAnswer(value: unknown): string {
  if (value === undefined || value === null || value === "") return "Não informado";
  const key = String(value).toLowerCase().trim();
  if (YES.has(key)) return "Sim";
  if (NO.has(key)) return "Não";
  return String(value);
}

/**
 * Pares pergunta/resposta na ordem do formulário. Resposta cuja pergunta foi
 * removida do modelo continua aparecendo (dado clínico não some em silêncio).
 */
export function answerRows(
  answers: Record<string, unknown> | null | undefined,
  questions: AnamnesisQuestion[],
): { key: string; question: string; answer: string }[] {
  const data = answers ?? {};
  const known = new Set(questions.map((q) => q.id));
  const rows = questions
    .filter((q) => q.id in data)
    .map((q) => ({ key: q.id, question: q.title, answer: formatAnswer(data[q.id]) }));
  const orphans = Object.keys(data)
    .filter((k) => !known.has(k))
    .map((k) => ({ key: k, question: "Pergunta removida do modelo", answer: formatAnswer(data[k]) }));
  return [...rows, ...orphans];
}
