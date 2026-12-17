import { useState } from "react";
import { toast } from "@/ui/ToastContext";
import { ApiError } from "@/lib/http/client";
import { formatLocalDate } from "@/lib/format/date";
import type { AgendaItem } from "./api";
import { useFreeSlots, useScheduleSession, useUpdateBooking } from "./hooks";

const label = (slot: string) => slot.slice(0, 5);

/**
 * Remarcar: escolhe um dia e um dos horários em que o procedimento cabe. O próprio
 * atendimento não bloqueia o novo horário, e a confirmação antiga deixa de valer.
 */
export function RescheduleModal({ item, onClose }: { item: AgendaItem; onClose: () => void }) {
  const updateSession = useScheduleSession();
  const updateBooking = useUpdateBooking();
  const [date, setDate] = useState(() => formatLocalDate(new Date(item.scheduled_at)));
  const [slot, setSlot] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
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
      toast.success("Atendimento remarcado. Avise a paciente pelo WhatsApp.");
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível remarcar.");
    }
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
          Hoje: {new Date(item.scheduled_at).toLocaleString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}.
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
