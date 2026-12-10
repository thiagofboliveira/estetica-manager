import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, ApiError } from "@/lib/http/client";
import { queryClient } from "@/lib/query/client";
import { toast } from "@/ui/ToastContext";

type PixSettings = { pix_key: string | null };
const KEY = ["app", "pix-settings"] as const;

/** Chave Pix usada para gerar o "copia e cola" da cobrança (RV-04). */
export function PixKeyCard() {
  const query = useQuery({ queryKey: KEY, queryFn: () => api.get<PixSettings>("/users/me/pix") });
  const [draft, setDraft] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: (pix_key: string) => api.put<PixSettings>("/users/me/pix", { pix_key }),
    onSuccess: (data) => queryClient.setQueryData(KEY, data),
  });

  const value = draft ?? query.data?.pix_key ?? "";

  async function submit(next: string) {
    setError(null);
    try {
      const saved = await save.mutateAsync(next);
      setDraft(null);
      toast.success(saved.pix_key ? "Chave Pix salva." : "Chave Pix removida.");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar a chave Pix.");
    }
  }

  return (
    <section
      aria-label="Chave Pix"
      style={{
        marginTop: 24,
        display: "flex",
        flexDirection: "column",
        gap: 10,
        background: "var(--bg-card)",
        border: "1px solid var(--border)",
        borderRadius: 14,
        padding: 18,
      }}
    >
      <h2 style={{ margin: 0, fontSize: 17 }}>Receber por Pix</h2>
      <p style={{ margin: 0, fontSize: 13.5, color: "var(--text-muted)" }}>
        Com a sua chave, a venda paga no Pix gera o <strong>Pix copia e cola</strong> com o valor certo, pronto para
        mandar no WhatsApp. O dinheiro cai direto na sua conta.
      </p>
      <label className="form__field">
        <span>Sua chave Pix</span>
        <input
          value={value}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="CPF/CNPJ (só números), +55DDDNÚMERO, e-mail ou chave aleatória"
          autoComplete="off"
          inputMode="email"
        />
        <span style={{ fontSize: "0.76rem", color: "var(--text-muted)" }}>
          Telefone precisa do +55 (ex.: +5587988130231): sem ele, 11 números seriam lidos como CPF.
        </span>
      </label>
      <p style={{ margin: 0, fontSize: 12.5, color: "#8a5a14" }}>
        Atenção: este Pix não avisa o sistema quando é pago. Confira o recebimento no app do seu banco.
      </p>
      {error && (
        <p role="alert" className="form__error">
          {error}
        </p>
      )}
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <button type="button" className="button tap-target" disabled={save.isPending} onClick={() => void submit(value)}>
          Salvar chave
        </button>
        {query.data?.pix_key && (
          <button
            type="button"
            className="button button--ghost tap-target"
            disabled={save.isPending}
            onClick={() => void submit("")}
          >
            Remover
          </button>
        )}
      </div>
    </section>
  );
}
