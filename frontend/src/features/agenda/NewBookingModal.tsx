import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ApiError } from "@/lib/http/client";
import type { Modality } from "./api";
import { formatDateToLocalInput } from "@/lib/format/date";
import { formatDuration } from "@/lib/format/duration";
import { useCreateBooking } from "./hooks";
import { useProcedures } from "@/features/procedures/hooks";
import { PatientPicker } from "@/features/sales/PatientPicker";
import type { Patient } from "@/features/patients/api";
import { toast } from "@/ui/ToastContext";

const schema = z.object({
  scheduled_at: z.string().min(1, "Data e horário são obrigatórios"),
  procedure_id: z.string().optional(),
  contact_name: z.string().optional(),
  contact_phone: z.string().optional(),
  remote: z.boolean(),
  note: z.string().optional(),
});

type FormValues = z.infer<typeof schema>;

type Props = {
  onClose: () => void;
  initialDateTime?: string;
  patientNameHint?: string;
  noteHint?: string;
};

/**
 * Novo agendamento: cliente do cadastro (ou contato novo com WhatsApp) e procedimento
 * do catálogo. Sem venda: ela nasce depois, ao concluir (o "Converter em venda" já
 * leva cliente e procedimento).
 */
export function NewBookingModal({ onClose, initialDateTime, patientNameHint, noteHint }: Props) {
  const createBooking = useCreateBooking();
  const proceduresQuery = useProcedures();
  const [serverError, setServerError] = useState<string | null>(null);
  const [patient, setPatient] = useState<Patient | null>(null);
  const [isNewContact, setIsNewContact] = useState(Boolean(patientNameHint));
  const [contactError, setContactError] = useState<string | null>(null);

  // Data padrão: prop initialDateTime ou hoje na próxima hora cheia (hora local)
  const now = new Date();
  now.setHours(now.getHours() + 1, 0, 0, 0);
  const localISOTime = initialDateTime || formatDateToLocalInput(now);

  const services = (proceduresQuery.data ?? []).filter((p) => p.is_active && p.type === "SERVICE");

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      scheduled_at: localISOTime,
      procedure_id: "",
      contact_name: patientNameHint || "",
      contact_phone: "",
      remote: false,
      note: noteHint || "",
    },
  });

  const selectedProcedure = services.find((p) => p.id === watch("procedure_id"));

  const submit = handleSubmit(async (values) => {
    setServerError(null);
    setContactError(null);

    if (isNewContact && !values.contact_name?.trim()) {
      setContactError("Informe o nome do contato.");
      return;
    }
    if (!isNewContact && !patient) {
      setContactError("Escolha a paciente ou cadastre um contato novo.");
      return;
    }

    try {
      await createBooking.mutateAsync({
        ...(isNewContact
          ? {
              patient_name_hint: values.contact_name!.trim(),
              patient_phone: values.contact_phone?.trim() || null,
            }
          : { patient_id: patient!.id }),
        procedure_id: values.procedure_id || null,
        scheduled_at: new Date(values.scheduled_at).toISOString(),
        modality: (values.remote ? "REMOTE" : "IN_PERSON") as Modality,
        note: values.note || null,
      });
      toast.success("Agendamento criado!");
      onClose();
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : "Erro ao criar o agendamento.");
    }
  });

  return (
    <div className="modal-backdrop">
      <div className="modal-card">
        <header className="modal-header">
          <h3>Novo agendamento</h3>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Fechar">
            ✕
          </button>
        </header>

        <p className="form__hint">
          Reserva o horário na agenda. A venda é registrada depois, ao concluir o atendimento.
        </p>

        <form onSubmit={submit} className="form">
          <div className="form__field">
            <span>Paciente *</span>
            {isNewContact ? (
              <>
                <input
                  {...register("contact_name")}
                  placeholder="Nome do contato"
                  aria-label="Nome do contato"
                  autoComplete="off"
                />
                <input
                  {...register("contact_phone")}
                  type="tel"
                  inputMode="tel"
                  placeholder="WhatsApp (opcional)"
                  aria-label="WhatsApp do contato"
                />
                <button
                  type="button"
                  className="button--text"
                  style={{ alignSelf: "flex-start", minHeight: 48 }}
                  onClick={() => {
                    setIsNewContact(false);
                    setContactError(null);
                  }}
                >
                  Buscar entre as pacientes cadastradas
                </button>
              </>
            ) : (
              <>
                <PatientPicker
                  selected={patient}
                  onSelect={(p) => {
                    setPatient(p);
                    setContactError(null);
                  }}
                  onClear={() => setPatient(null)}
                />
                {!patient && (
                  <button
                    type="button"
                    className="button--text"
                    style={{ alignSelf: "flex-start", minHeight: 48 }}
                    onClick={() => {
                      setIsNewContact(true);
                      setContactError(null);
                    }}
                  >
                    É um contato novo (sem cadastro ainda)
                  </button>
                )}
              </>
            )}
            {contactError && (
              <span role="alert" className="form__error">
                {contactError}
              </span>
            )}
          </div>

          <label className="form__field">
            <span>Procedimento</span>
            <select {...register("procedure_id")}>
              <option value="">Ainda não definido</option>
              {services.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                  {p.duration_minutes ? ` · ${formatDuration(p.duration_minutes)}` : ""}
                </option>
              ))}
            </select>
            {selectedProcedure && (
              <span className="form__hint">
                {selectedProcedure.duration_minutes
                  ? `A agenda reserva ${formatDuration(selectedProcedure.duration_minutes)}.`
                  : "Sem duração cadastrada: a agenda usa o horário padrão."}
              </span>
            )}
          </label>

          <label className="form__field">
            <span>Data e horário *</span>
            <input {...register("scheduled_at")} type="datetime-local" />
            {errors.scheduled_at && (
              <span role="alert" className="form__error">
                {errors.scheduled_at.message}
              </span>
            )}
          </label>

          <label className="radio-label" style={{ minHeight: 48 }}>
            <input type="checkbox" {...register("remote")} />
            <span>Atendimento remoto (videochamada)</span>
          </label>

          <label className="form__field">
            <span>Observações</span>
            <textarea {...register("note")} rows={2} placeholder="ex: primeira avaliação, dúvidas" />
          </label>

          {serverError && (
            <p role="alert" className="form__error">
              {serverError}
            </p>
          )}

          <div className="form__actions">
            <button type="submit" disabled={isSubmitting} className="tap-target">
              {isSubmitting ? "Salvando…" : "Agendar"}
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
