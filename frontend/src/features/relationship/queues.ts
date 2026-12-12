/** RR-01: as filas da tela de Relacionamento e o `?fila=` da URL. */
export const QUEUES = [
  { id: "retorno", label: "Retorno", emoji: "🎯" },
  { id: "aniversarios", label: "Aniversários", emoji: "🎂" },
  { id: "inativas", label: "Clientes paradas", emoji: "💤" },
  { id: "pacotes", label: "Pacotes sem horário", emoji: "📦" },
  { id: "modelos", label: "Modelos de mensagem", emoji: "📢" },
] as const;

export type QueueId = (typeof QUEUES)[number]["id"];

/** Valor desconhecido ou ausente cai em "retorno", a fila que mais rende. */
export function parseQueue(raw: string | null): QueueId {
  return QUEUES.find((f) => f.id === raw)?.id ?? "retorno";
}
