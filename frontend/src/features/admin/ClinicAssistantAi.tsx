import { useEffect, useState } from "react";
import { api } from "@/lib/http/client";
import { toast } from "@/ui/ToastContext";
import styles from "./ClinicAssistantAi.module.css";

/** Estado da IA do assistente da clínica e o uso do mês (DEC-08). */
export interface AssistantAiSettings {
  clinic_id: string;
  enabled: boolean;
  monthly_cap: number;
  month_answered: number;
  month_not_answered: number;
  month_sensitive: number;
  month_tokens_in: number;
  month_tokens_out: number;
  provider_configured: boolean;
}

const url = (clinicId: string) => `/super-admin/clinics/${clinicId}/assistant-ai`;

/**
 * Liga/desliga a IA do chat da página pública desta clínica e ajusta o teto de
 * respostas por mês. Salva na hora, separado do formulário da clínica: é uma
 * chave de operação, não um dado cadastral.
 */
export function ClinicAssistantAi({ clinicId }: { clinicId: string }) {
  const [data, setData] = useState<AssistantAiSettings | null>(null);
  const [cap, setCap] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .get<AssistantAiSettings>(url(clinicId))
      .then((d) => {
        if (!alive) return;
        setData(d);
        setCap(String(d.monthly_cap));
      })
      .catch((e: unknown) => alive && setError(e instanceof Error ? e.message : "Erro ao carregar."));
    return () => {
      alive = false;
    };
  }, [clinicId]);

  async function save(body: { enabled?: boolean; monthly_cap?: number }) {
    setSaving(true);
    try {
      const d = await api.put<AssistantAiSettings>(url(clinicId), body);
      setData(d);
      setCap(String(d.monthly_cap));
      toast.success(
        body.enabled === undefined ? "Teto atualizado." : d.enabled ? "IA do assistente ligada." : "IA do assistente desligada.",
      );
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : "Não foi possível salvar.");
    } finally {
      setSaving(false);
    }
  }

  if (error) return <p className={styles.error}>IA do assistente: {error}</p>;
  if (!data) return <p className={styles.muted}>Carregando IA do assistente…</p>;

  const capNumber = Number.parseInt(cap, 10);
  const capValid = Number.isInteger(capNumber) && capNumber >= 0 && String(capNumber) === cap.trim();

  return (
    <section className={styles.card} aria-label="IA do assistente">
      <label className={styles.toggle}>
        <input
          type="checkbox"
          checked={data.enabled}
          disabled={saving}
          onChange={(e) => save({ enabled: e.target.checked })}
        />
        <span>
          <strong>IA no chat da página pública</strong>
          <span className={styles.hint}>
            Responde o texto livre das pacientes só com o que a clínica cadastrou. Desligada, o chat segue com os botões.
          </span>
        </span>
      </label>

      {!data.provider_configured && (
        <p className={styles.warning}>Sem chave de IA no servidor: mesmo ligada, a IA não responde.</p>
      )}

      <div className={styles.capRow}>
        <label htmlFor={`cap-${clinicId}`}>Teto de respostas por mês</label>
        <input
          id={`cap-${clinicId}`}
          inputMode="numeric"
          value={cap}
          onChange={(e) => setCap(e.target.value)}
        />
        <button
          type="button"
          disabled={saving || !capValid || capNumber === data.monthly_cap}
          onClick={() => save({ monthly_cap: capNumber })}
        >
          Salvar teto
        </button>
      </div>

      <dl className={styles.usage}>
        <div>
          <dt>Respondidas pela IA</dt>
          <dd>
            {data.month_answered} de {data.monthly_cap}
          </dd>
        </div>
        <div>
          <dt>Ficaram para a profissional</dt>
          <dd>{data.month_not_answered}</dd>
        </div>
        <div>
          <dt>Saúde/reclamação (sem IA)</dt>
          <dd>{data.month_sensitive}</dd>
        </div>
        <div>
          <dt>Tokens (entrada / saída)</dt>
          <dd>
            {data.month_tokens_in.toLocaleString("pt-BR")} / {data.month_tokens_out.toLocaleString("pt-BR")}
          </dd>
        </div>
      </dl>
      <p className={styles.muted}>Uso do mês corrente, somando todas as profissionais da clínica.</p>
    </section>
  );
}
