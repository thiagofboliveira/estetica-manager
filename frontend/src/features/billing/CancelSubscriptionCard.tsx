import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "@/lib/http/client";
import { cancelSubscription, getSubscriptionStatus } from "./billingApi";

function fmtDate(iso: string | null | undefined): string {
  return iso ? new Date(iso).toLocaleDateString("pt-BR") : "";
}

/** Só aparece para quem já tem assinatura paga (ativa ou já cancelada). */
export function CancelSubscriptionCard() {
  const qc = useQueryClient();
  const [confirming, setConfirming] = useState(false);

  const { data } = useQuery({
    queryKey: ["billing-status"],
    queryFn: getSubscriptionStatus,
    retry: false,
  });

  const cancel = useMutation({
    mutationFn: cancelSubscription,
    onSuccess: (fresh) => {
      qc.setQueryData(["billing-status"], fresh);
      setConfirming(false);
    },
  });

  if (!data) return null;

  if (data.status === "CANCELED") {
    return (
      <div role="status" style={boxStyle}>
        Assinatura cancelada. Você continua com acesso
        {data.current_period_end ? ` até ${fmtDate(data.current_period_end)}` : ""}.
      </div>
    );
  }

  if (data.status !== "ACTIVE") return null;

  return (
    <div style={boxStyle}>
      <strong>Sua assinatura está ativa</strong>
      {data.current_period_end && <span> · renova em {fmtDate(data.current_period_end)}</span>}
      {!data.can_manage ? (
        // CR-48: o servidor recusaria (403); não oferecer o botão.
        <p style={{ margin: "0.75rem 0 0" }}>Só a administradora da clínica pode cancelar o plano.</p>
      ) : (
      <div style={{ marginTop: "0.75rem" }}>
        {!confirming ? (
          <button type="button" onClick={() => setConfirming(true)}>
            Cancelar assinatura
          </button>
        ) : (
          <>
            <p>
              Ao cancelar, não haverá novas cobranças e você mantém o acesso até o fim do período
              já pago.
            </p>
            <button type="button" disabled={cancel.isPending} onClick={() => cancel.mutate()}>
              {cancel.isPending ? "Cancelando…" : "Confirmar cancelamento"}
            </button>{" "}
            <button type="button" onClick={() => setConfirming(false)}>
              Voltar
            </button>
          </>
        )}
        {cancel.isError && (
          <p role="alert" style={{ color: "#8f3128" }}>
            {/* 403: só a administradora cancela o plano da clínica; o servidor diz isso. */}
            {cancel.error instanceof ApiError && cancel.error.status === 403
              ? cancel.error.message
              : "Não foi possível cancelar agora. Tente novamente em instantes."}
          </p>
        )}
      </div>
      )}
    </div>
  );
}

const boxStyle: React.CSSProperties = {
  maxWidth: 720,
  margin: "0 auto 1.5rem",
  padding: "1rem 1.25rem",
  border: "1px solid var(--border, #e5e7eb)",
  borderRadius: 12,
};
