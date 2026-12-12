import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "@/lib/http/client";
import { toast } from "@/ui/ToastContext";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import { formatBRL } from "@/lib/money/format";
import { cmp, money } from "@/lib/money/money";
import { qk } from "@/lib/query/keys";

type Receipt = {
  amount: string;
  payment_method: string;
  receipt_message: string;
  charge_message: string | null;
  pix_payload: string | null;
  pix_configured: boolean;
  /** Quanto é pago no Pix: igual a `amount` se a venda é toda no Pix, menor na venda dividida. */
  pix_amount: string | null;
  patient_name: string;
  patient_phone: string | null;
  consent_whatsapp: boolean;
};

async function copy(text: string, ok: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast.success(ok);
  } catch {
    toast.error("Não consegui copiar. Selecione e copie manualmente.");
  }
}

/** Depois da venda: cobrar por Pix (copia e cola) e mandar o recibo no WhatsApp. */
export function SaleReceiptActions({ saleId }: { saleId: string }) {
  const query = useQuery({
    queryKey: [...qk.sales(), saleId, "receipt"],
    queryFn: () => api.get<Receipt>(`/sales/${saleId}/receipt`),
    staleTime: 0,
  });
  const r = query.data;
  if (!r) return null;

  // Só abre o WhatsApp direto se a cliente consentiu; senão, copia o texto.
  const wa = (message: string) => (r.consent_whatsapp ? toWhatsAppUrl(r.patient_phone, message) : null);
  const chargeUrl = r.charge_message ? wa(r.charge_message) : null;
  const receiptUrl = wa(r.receipt_message);

  return (
    <div
      role="region"
      aria-label="Cobrança e recibo"
      style={{ display: "flex", flexDirection: "column", gap: 10, marginTop: 12 }}
    >
      {r.pix_payload && r.charge_message && (
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button
            type="button"
            className="button tap-target"
            onClick={() => void copy(r.pix_payload!, "Pix copia e cola copiado!")}
          >
            📋 Copiar Pix copia e cola
          </button>
          {chargeUrl ? (
            <a className="button button--secondary tap-target" href={chargeUrl} target="_blank" rel="noreferrer">
              Enviar cobrança no WhatsApp
            </a>
          ) : (
            <button
              type="button"
              className="button button--secondary tap-target"
              onClick={() => void copy(r.charge_message!, "Mensagem de cobrança copiada!")}
            >
              Copiar mensagem de cobrança
            </button>
          )}
        </div>
      )}
      {r.pix_payload && r.pix_amount && cmp(money(r.pix_amount), money(r.amount)) < 0 && (
        <p style={{ margin: 0, fontSize: 13 }}>Cobrar {formatBRL(money(r.pix_amount))} no Pix (o resto é de outra forma).</p>
      )}
      {(r.payment_method === "PIX" || r.pix_amount) && !r.pix_configured && (
        <p style={{ margin: 0, fontSize: 13, color: "var(--text-muted)" }}>
          Quer gerar o Pix copia e cola?{" "}
          <Link to="/financeiro">Cadastre sua chave Pix</Link>.
        </p>
      )}
      {r.pix_payload && (
        <p style={{ margin: 0, fontSize: 12.5, color: "#8a5a14" }}>
          Este Pix não avisa o sistema quando é pago: confira o recebimento no app do seu banco.
        </p>
      )}
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        {receiptUrl ? (
          <a className="button button--ghost tap-target" href={receiptUrl} target="_blank" rel="noreferrer">
            🧾 Enviar recibo no WhatsApp
          </a>
        ) : (
          <button
            type="button"
            className="button button--ghost tap-target"
            onClick={() => void copy(r.receipt_message, "Recibo copiado!")}
          >
            🧾 Copiar recibo
          </button>
        )}
      </div>
    </div>
  );
}
