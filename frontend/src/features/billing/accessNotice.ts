import type { SubscriptionStatus } from "./billingApi";

export type AccessNotice = {
  kind: "pastDueGrace" | "pastDueBlocked" | "canceledEnded" | "trialEnded";
  text: string;
  cta: string;
  /** Link da fatura no Asaas (abre fora do app); sem ele, vai para /assinatura. */
  invoiceUrl: string | null;
};

/** "20/12 às 14:30" — o prazo vem do backend em UTC; quem exibe converte. */
export function formatDeadline(iso: string, timeZone?: string): string {
  const d = new Date(iso);
  const day = d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", timeZone });
  const time = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone });
  return `${day} às ${time}`;
}

/**
 * Aviso de cobrança que a faixa do topo mostra fora do teste e da assinatura em
 * dia. Usa o estado único do backend (`display_status`): antes, renovação
 * recusada não avisava nada (ainda com acesso) ou aparecia como "degustação
 * encerrada" (sem acesso). null = não há o que avisar.
 */
export function accessNotice(
  status: Pick<
    SubscriptionStatus,
    "display_status" | "is_subscription_active" | "access_until" | "invoice_url"
  >,
  timeZone?: string,
): AccessNotice | null {
  const invoiceUrl = status.invoice_url ?? null;
  switch (status.display_status) {
    case "PAST_DUE":
      if (status.is_subscription_active) {
        // Sem prazo informado não inventamos data: um dia errado é pior que nenhum.
        const until = status.access_until
          ? ` Seu acesso segue até ${formatDeadline(status.access_until, timeZone)}.`
          : "";
        return {
          kind: "pastDueGrace",
          text: `Não conseguimos cobrar a renovação do seu plano.${until}`,
          cta: "Pagar agora",
          invoiceUrl,
        };
      }
      return {
        kind: "pastDueBlocked",
        text: "A renovação não foi paga e o acesso está suspenso.",
        cta: "Regularizar",
        invoiceUrl,
      };
    case "CANCELED":
      if (status.is_subscription_active) return null; // cancelou, mas o período pago vale
      return {
        kind: "canceledEnded",
        text: "Sua assinatura terminou. Escolha um plano para voltar a usar a Lumina.",
        cta: "Escolher plano",
        invoiceUrl: null,
      };
    case "TRIAL_EXPIRED":
    case "NONE":
      return {
        kind: "trialEnded",
        text: "Período de degustação encerrado. Ative seu plano para continuar acessando todos os recursos da Lumina sem interrupções.",
        cta: "Escolher Plano",
        invoiceUrl: null,
      };
    default:
      return null;
  }
}
