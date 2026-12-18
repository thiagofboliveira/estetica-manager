import { useState } from "react";
import { toast } from "@/ui/ToastContext";
import { ApiError } from "@/lib/http/client";
import { formatLocalDate } from "@/lib/format/date";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import { IconWhatsApp } from "@/ui/icons";
import { sessionsApi, type AgendaItem } from "./api";
import { useFreeSlots, useScheduleSession, useUpdateBooking } from "./hooks";

const label = (slot: string) => slot.slice(0, 5);

/** Depois de remarcar: a mensagem pronta para avisar a paciente (null = não deu para montar). */
type Done = { when: string; message: string | null };

const whenLabel = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

/**
 * Remarcar: escolhe um dia e um dos horários em que o procedimento cabe. O próprio
 * atendimento não bloqueia o novo horário, e a confirmação antiga deixa de valer.
 * Remarcado, oferece avisar a paciente pelo WhatsApp com o link de confirmação.
 */
export function RescheduleModal({ item, onClose }: { item: AgendaItem; onClose: () => void }) {
  const updateSession = useScheduleSession();
  const updateBooking = useUpdateBooking();
  const [date, setDate] = useState(() => formatLocalDate(new Date(item.scheduled_at)));
  const [slot, setSlot] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<Done | null>(null);
  const slotsQuery = useFreeSlots(date, item.procedure_id ?? undefined, item.id);
  const slots = slotsQuery.data?.slots ?? [];

  async function confirm() {
    if (!slot) return;
    setError(null);
    // Mesma convenção dos demais formulários: dia + hora no fuso do aparelho.
    const scheduled_at = new Date(`${date}T${slot}`).toISOString();
    try {
      if (item.type === "BOOKING") {
        await updateBooking.mutateAsync({ id: item.id, payload: { scheduled_at } });
      } else {
        await updateSession.mutateAsync({ id: item.id, payload: { scheduled_at } });
      }
      toast.success("Atendimento remarcado.");
      // A mensagem é opcional: se não vier, a remarcação já valeu.
      const message = await sessionsApi
        .getRescheduleMessage(item.id)
        .then((r) => r.message)
        .catch(() => null);
      setDone({ when: scheduled_at, message });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível remarcar.");
    }
  }

  if (done) {
    return <RescheduleDone item={item} done={done} onClose={onClose} />;
  }

  return (
    <div className="modal-backdrop">
      <div className="modal-card" role="dialog" aria-modal="true" aria-label="Remarcar atendimento">
        <header className="modal-header">
          <h3>Remarcar {item.patient_name}</h3>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Fechar">
            ✕
          </button>
        </header>
        <p className="form__hint">
          Hoje: {whenLabel(item.scheduled_at)}.
          A confirmação anterior deixa de valer.
        </p>

        <div className="form">
          <label className="form__field">
            <span>Novo dia</span>
            <input
              type="date"
              value={date}
              min={formatLocalDate(new Date())}
              onChange={(e) => {
                setDate(e.target.value);
                setSlot(null);
              }}
            />
          </label>

          <div className="form__field">
            <span>Horários livres</span>
            {slotsQuery.isPending ? (
              <p className="form__hint">Calculando horários…</p>
            ) : slots.length === 0 ? (
              <p className="form__hint">Nenhum horário livre neste dia. Tente outro dia.</p>
            ) : (
              <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
                {slots.map((s) => (
                  <button
                    key={s}
                    type="button"
                    className={`tab-button tap-target`}
                    aria-pressed={slot === s}
                    onClick={() => setSlot(s)}
                    style={{
                      minWidth: 72,
                      border: "1px solid var(--border)",
                      borderRadius: 8,
                      background: slot === s ? "var(--accent)" : "var(--bg-card)",
                      color: slot === s ? "#fff" : "var(--text-h)",
                      fontSize: 16,
                    }}
                  >
                    {label(s)}
                  </button>
                ))}
              </div>
            )}
          </div>

          {error && (
            <p role="alert" className="form__error">
              {error}
            </p>
          )}

          <div className="form__actions">
            <button
              type="button"
              className="tap-target"
              disabled={!slot || updateSession.isPending || updateBooking.isPending}
              onClick={() => void confirm()}
            >
              Remarcar
            </button>
            <button type="button" className="tap-target button--ghost" onClick={onClose}>
              Cancelar
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/**
 * Passo 2: avisar a paciente. WhatsApp só com consentimento e telefone (mesma regra
 * da confirmação na agenda); sem isso, copia a mensagem para enviar como preferir.
 */
function RescheduleDone({ item, done, onClose }: { item: AgendaItem; done: Done; onClose: () => void }) {
  const url = done.message && item.consent_whatsapp ? toWhatsAppUrl(item.patient_phone, done.message) : null;

  async function copy() {
    if (!done.message) return;
    try {
      await navigator.clipboard.writeText(done.message);
      toast.success("Mensagem copiada! Cole no WhatsApp da paciente.");
    } catch {
      toast.error("Não consegui copiar. Selecione e copie manualmente.");
    }
  }

  return (
    <div className="modal-backdrop">
      <div className="modal-card" role="dialog" aria-modal="true" aria-label="Avisar a paciente">
        <header className="modal-header">
          <h3>Remarcado para {whenLabel(done.when)}</h3>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Fechar">
            ✕
          </button>
        </header>

        {done.message ? (
          <>
            <p className="form__hint">Avise {item.patient_name} e peça a confirmação do novo horário:</p>
            <p
              style={{
                whiteSpace: "pre-wrap",
                overflowWrap: "anywhere",
                padding: "10px 12px",
                borderRadius: 8,
                background: "var(--bg-muted, #f6f4f0)",
                fontSize: 15,
              }}
            >
              {done.message}
            </p>
          </>
        ) : (
          <p className="form__hint">Não consegui montar a mensagem. Avise a paciente pelo WhatsApp.</p>
        )}

        <div className="form__actions">
          {url ? (
            <a href={url} target="_blank" rel="noopener noreferrer" className="button tap-target" onClick={onClose}>
              <IconWhatsApp width="16" height="16" /> Enviar no WhatsApp
            </a>
          ) : done.message ? (
            <button type="button" className="tap-target" onClick={() => void copy()}>
              Copiar mensagem
            </button>
          ) : null}
          <button type="button" className="tap-target button--ghost" onClick={onClose}>
            {done.message ? "Agora não" : "Fechar"}
          </button>
        </div>
        {done.message && !url && (
          <p className="form__hint">
            {item.patient_phone
              ? "A paciente não autorizou WhatsApp: copie e envie como preferir."
              : "A paciente está sem telefone no cadastro: copie e envie como preferir."}
          </p>
        )}
      </div>
    </div>
  );
}

