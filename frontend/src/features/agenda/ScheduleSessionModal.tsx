import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ApiError } from "@/lib/http/client";
import type { OpenPackage } from "./api";
import { formatDateToLocalInput } from "@/lib/format/date";
import { salesApi } from "@/features/sales/api";
import { conflictingDates, pendingSessionsOf, weeklyDates } from "./repeatWeekly";
import { sessionsApi } from "./api";
import { useScheduleSession } from "./hooks";
import { toast } from "@/ui/ToastContext";

const schema = z.object({
  scheduled_at: z.string().min(1, "Data e horário são obrigatórios"),
  notes: z.string().optional(),
});

type FormValues = z.infer<typeof schema>;

type Props = {
  pkg: OpenPackage;
  onClose: () => void;
};

export function ScheduleSessionModal({ pkg, onClose }: Props) {
  const scheduleSession = useScheduleSession();
  const [serverError, setServerError] = useState<string | null>(null);

  // Data/hora padrão: amanhã às 10:00 (hora local)
  const defaultDate = new Date();
  defaultDate.setDate(defaultDate.getDate() + 1);
  defaultDate.setHours(10, 0, 0, 0);
  
  const localISOTime = formatDateToLocalInput(defaultDate);

  // RA-07: repetir toda semana, uma sessão pendente por semana, no mesmo dia e horário.
  const [repeatWeekly, setRepeatWeekly] = useState(false);
  const [repeatCount, setRepeatCount] = useState(pkg.pending_sessions);
  const saleQuery = useQuery({
    queryKey: ["sale", pkg.sale_id],
    queryFn: () => salesApi.get(pkg.sale_id),
    enabled: repeatWeekly,
    staleTime: 0,
    gcTime: 0,
  });
  const pending = pendingSessionsOf(saleQuery.data?.sessions ?? [], pkg.sale_item_id);
  const maxRepeat = Math.min(pending.length || pkg.pending_sessions, 52);
  const count = Math.max(1, Math.min(repeatCount, maxRepeat));

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      scheduled_at: localISOTime,
      notes: "",
    },
  });

  const startValue = watch("scheduled_at");
  const previewDates = repeatWeekly ? weeklyDates(startValue, count) : [];
  const rangeFrom = previewDates[0]?.slice(0, 10) ?? "";
  const rangeTo = previewDates.at(-1)?.slice(0, 10) ?? "";
  const agendaQuery = useQuery({
    queryKey: ["agenda-conflicts", rangeFrom, rangeTo],
    queryFn: () => sessionsApi.getAgenda(rangeFrom, rangeTo),
    enabled: repeatWeekly && Boolean(rangeFrom && rangeTo),
    staleTime: 0,
  });
  const conflicts = conflictingDates(previewDates, agendaQuery.data ?? []);

  const submit = handleSubmit(async (values) => {
    if (repeatWeekly) {
      if (pending.length === 0) {
        setServerError("Não consegui carregar as sessões do pacote. Tente de novo.");
        return;
      }
      setServerError(null);
      const dates = weeklyDates(values.scheduled_at, count);
      let done = 0;
      try {
        for (let i = 0; i < dates.length; i++) {
          await scheduleSession.mutateAsync({
            id: pending[i].id,
            payload: {
              scheduled_at: new Date(dates[i]).toISOString(),
              status: "SCHEDULED",
              notes: i === 0 ? values.notes || null : null,
            },
          });
          done += 1;
        }
        toast.success(`${done} ${done === 1 ? "sessão agendada" : "sessões agendadas"}, uma por semana.`);
        onClose();
      } catch (e) {
        const why = e instanceof ApiError ? e.message : "Erro ao agendar sessão.";
        setServerError(
          done > 0
            ? `${done} de ${dates.length} sessões ficaram marcadas. A de ${new Date(dates[done]).toLocaleDateString("pt-BR")} não deu: ${why} As outras seguem sem horário; agende-as depois.`
            : why,
        );
      }
      return;
    }
    if (!pkg.next_pending_session_id) {
      setServerError("Nenhuma sessão pendente encontrada neste pacote.");
      return;
    }

    setServerError(null);
    try {
      await scheduleSession.mutateAsync({
        id: pkg.next_pending_session_id,
        payload: {
          scheduled_at: new Date(values.scheduled_at).toISOString(),
          status: "SCHEDULED",
          notes: values.notes || null,
        },
      });
      toast.success("Sessão agendada com sucesso!");
      onClose();
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : "Erro ao agendar sessão.");
    }
  });

  return (
    <div className="modal-backdrop">
      <div className="modal-card">
        <header className="modal-header">
          <h3>Agendar Sessão de Pacote</h3>
          <button type="button" className="modal-close" onClick={onClose}>
            ✕
          </button>
        </header>

        <div className="modal-info">
          <p>
            <strong>Paciente:</strong> {pkg.patient_name}
          </p>
          <p>
            <strong>Procedimento:</strong> {pkg.procedure_name} (Sessão {pkg.used_sessions + 1} de {pkg.total_sessions})
          </p>
        </div>

        <form onSubmit={submit} className="form">
          <label className="form__field">
            <span>Data e Horário do Atendimento *</span>
            <input {...register("scheduled_at")} type="datetime-local" />
            {errors.scheduled_at && (
              <span role="alert" className="form__error">
                {errors.scheduled_at.message}
              </span>
            )}
          </label>

          {pkg.pending_sessions > 1 && (
            <div className="form__field">
              <label style={{ display: "flex", alignItems: "center", gap: "10px", minHeight: "48px" }}>
                <input
                  type="checkbox"
                  checked={repeatWeekly}
                  onChange={(e) => setRepeatWeekly(e.target.checked)}
                  style={{ width: 22, height: 22 }}
                />
                <span>Repetir toda semana, no mesmo dia e horário</span>
              </label>
              {repeatWeekly && (
                <>
                  <label className="form__field">
                    <span>Quantas sessões marcar (de {pkg.pending_sessions} restantes)</span>
                    <input
                      type="number"
                      min={1}
                      max={maxRepeat}
                      value={repeatCount}
                      onChange={(e) => setRepeatCount(Number(e.target.value) || 1)}
                    />
                  </label>
                  <ul aria-label="Datas das sessões" style={{ margin: 0, paddingLeft: "18px", fontSize: "14px" }}>
                    {previewDates.map((d, i) => (
                      <li key={d} style={conflicts.has(d) ? { color: "var(--danger)", fontWeight: 600 } : undefined}>
                        {conflicts.has(d) ? "⚠ " : ""}Sessão {pkg.used_sessions + i + 1}:{" "}
                        {new Date(d).toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit" })} às{" "}
                        {new Date(d).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}
                        {conflicts.has(d) ? " — já tem atendimento neste horário" : ""}
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}

          <label className="form__field">
            <span>Observações da sessão</span>
            <textarea {...register("notes")} rows={2} placeholder="ex: Aplicar na região frontal" />
          </label>

          {serverError && (
            <p role="alert" className="form__error">
              {serverError}
            </p>
          )}

          <div className="form__actions">
            <button type="submit" disabled={isSubmitting} className="tap-target">
              {isSubmitting ? "Agendando…" : repeatWeekly ? `Agendar ${count} ${count === 1 ? "sessão" : "sessões"}` : "Confirmar Agendamento"}
            </button>
            <button type="button" onClick={onClose} className="tap-target button--ghost">
              Cancelar
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
