import { formatLocalDate } from "@/lib/format/date";

/** Valor a enviar à API: `undefined` quando a venda é de hoje (o backend usa o dia dela). */
export function soldOnPayload(value: string | null): string | undefined {
  return value && value !== formatLocalDate() ? value : undefined;
}
