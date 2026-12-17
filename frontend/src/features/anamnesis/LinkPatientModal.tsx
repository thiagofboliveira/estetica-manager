import { useState } from "react";
import { toast } from "@/ui/ToastContext";
import { escapeToClose, focusModal } from "@/ui/modalA11y";
import { ApiError } from "@/lib/http/client";
import { PatientPicker } from "@/features/sales/PatientPicker";
import type { Patient } from "@/features/patients/api";
import type { AnamnesisSubmission } from "./api";
import { useLinkSubmissionPatient } from "./hooks";
import styles from "./LinkPatientModal.module.css";

/**
 * Ficha que chegou solta (link geral, sem telefone ou com telefone de mais de uma cliente):
 * a profissional escolhe de quem é. O sistema só liga sozinho quando tem certeza.
 */
export function LinkPatientModal({ submission, onClose }: { submission: AnamnesisSubmission; onClose: () => void }) {
  const [patient, setPatient] = useState<Patient | null>(null);
  const link = useLinkSubmissionPatient();

  async function confirm() {
    if (!patient) return;
    try {
      await link.mutateAsync({ submissionId: submission.id, patientId: patient.id });
      toast.success(`Ficha vinculada a ${patient.name}. Os alertas já aparecem na agenda dela.`);
      onClose();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Não consegui vincular a ficha. Tente de novo.");
    }
  }

  return (
    <div className={styles.overlay} onClick={onClose} ref={focusModal} tabIndex={-1} onKeyDown={escapeToClose(onClose)}>
      <div
        className={styles.modal}
        role="dialog"
        aria-modal="true"
        aria-labelledby="link-patient-title"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="link-patient-title" className={styles.title}>
          De quem é esta ficha?
        </h2>
        <p className={styles.text}>
          Preenchida como <strong>{submission.patient_name}</strong>
          {submission.patient_phone ? ` (${submission.patient_phone})` : ", sem telefone"}. Confira o nome antes de
          vincular: os alertas clínicos e o termo assinado vão para a ficha da paciente escolhida.
        </p>
        <PatientPicker selected={patient} onSelect={setPatient} onClear={() => setPatient(null)} />
        <div className={styles.actions}>
          <button type="button" className="button button--ghost tap-target" onClick={onClose}>
            Cancelar
          </button>
          <button
            type="button"
            className="button tap-target"
            disabled={!patient || link.isPending}
            onClick={() => void confirm()}
          >
            {link.isPending ? "Vinculando…" : "Vincular"}
          </button>
        </div>
      </div>
    </div>
  );
}
