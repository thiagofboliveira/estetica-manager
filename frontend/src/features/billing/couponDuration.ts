import { formatBRL } from "@/lib/money/format";
import { money } from "@/lib/money/money";
import type { CouponValidation } from "./billingApi";

/**
 * Quanto tempo o desconto dura, em linguagem da cliente. Sem isso ela entende
 * que paga o valor com desconto para sempre. null = o desconto não tem prazo
 * (cupom permanente), então não há o que avisar.
 *
 * O preço cheio vem do backend (`original_amount`): o front não calcula valor.
 */
export function couponDurationNote(
  coupon: Pick<CouponValidation, "duration_charges" | "original_amount">,
): string | null {
  const n = coupon.duration_charges;
  if (n == null) return null;
  const fullPrice = formatBRL(money(coupon.original_amount));
  const quando = n === 1 ? "só na 1ª cobrança" : `nas ${n} primeiras cobranças`;
  return `O desconto vale ${quando}. Depois, volta a ${fullPrice}.`;
}
