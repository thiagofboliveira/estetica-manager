import type { PatientBirthday } from "./campaignsApi";
import type { PatientRetentionCard, ReengagementPatient } from "@/features/retention/api";
import { IconWhatsApp } from "@/ui/icons";
import { MESSAGES, fillTemplate, firstName } from "@/lib/constants/messages";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import styles from "./WhatsAppCampaignsPage.module.css";

export function BirthdayCard({ item }: { item: PatientBirthday }) {
  return (
    <div className={styles.campaignCard}>
      <div className={styles.cardHeader}>
        <div className={styles.cardPatientInfo}>
          <h3 className={styles.patientName}>{item.patient_name}</h3>
          <span className={styles.patientMeta}>
            🎂 {item.formatted_date}
            {item.patient_phone ? ` • ${item.patient_phone}` : " • Sem telefone"}
          </span>
        </div>

        <span className={`${styles.badge} ${item.is_today ? styles.badgeToday : styles.badgeUpcoming}`}>
          {item.is_today ? "🎉 É HOJE!" : `Em ${item.days_until} dia(s)`}
        </span>
      </div>

      <div className={styles.messagePreview}>
        <span className={styles.messageTag}>Mensagem de Aniversário com Mimo:</span>
        "Oi {item.patient_name.split(" ")[0]}! 🎉 Passando para desejar um Feliz Aniversário! Preparamos um presente especial para você: um mimo exclusivo no seu próximo procedimento este mês..."
      </div>

      {item.whatsapp_url ? (
        <a
          href={item.whatsapp_url}
          target="_blank"
          rel="noreferrer"
          className={styles.wppButton}
        >
          <IconWhatsApp width="16" height="16" />
          <span>Enviar Parabéns no WhatsApp</span>
        </a>
      ) : (
        <button
          type="button"
          disabled
          className={styles.wppButtonDisabled}
          title="Cadastre o telefone no prontuário para habilitar o WhatsApp"
        >
          <IconWhatsApp width="16" height="16" />
          <span>Telefone não cadastrado</span>
        </button>
      )}
    </div>
  );
}

export function ReturnOpportunityCard({ card }: { card: PatientRetentionCard }) {
  const firstName = card.patient_name.split(" ")[0];
  const procName = card.primary_opportunity?.procedure_name || "seu procedimento";
  const defaultMessage = `Oi ${firstName}! ✨ Lembrei de você hoje. Já está na hora de fazermos a manutenção do seu ${procName} para garantir o melhor resultado duradouro. Como está sua agenda essa semana?`;

  const whatsappUrl = toWhatsAppUrl(card.patient_phone, defaultMessage);

  return (
    <div className={styles.campaignCard}>
      <div className={styles.cardHeader}>
        <div className={styles.cardPatientInfo}>
          <h3 className={styles.patientName}>{card.patient_name}</h3>
          <span className={styles.patientMeta}>
            {card.primary_opportunity?.procedure_name} • Previsão de retorno
          </span>
        </div>

        <span className={`${styles.badge} ${styles.badgeReturn}`}>
          {card.primary_opportunity?.timing === "OVERDUE"
            ? "Vencido"
            : card.primary_opportunity?.timing === "DUE"
            ? "Na Janela Ideal"
            : "Em breve"}
        </span>
      </div>

      <div className={styles.messagePreview}>
        <span className={styles.messageTag}>Mensagem de Retoque / Manutenção:</span>
        "{defaultMessage}"
      </div>

      {whatsappUrl ? (
        <a
          href={whatsappUrl}
          target="_blank"
          rel="noreferrer"
          className={styles.wppButton}
        >
          <IconWhatsApp width="16" height="16" />
          <span>Chamar para Retorno</span>
        </a>
      ) : (
        <button type="button" disabled className={styles.wppButtonDisabled}>
          <IconWhatsApp width="16" height="16" />
          <span>Sem telefone</span>
        </button>
      )}
    </div>
  );
}

export function InactivePatientCard({
  patient,
  isNeverTreated,
}: {
  patient: ReengagementPatient;
  isNeverTreated?: boolean;
}) {
  const message = fillTemplate(MESSAGES.RETENTION.WHATSAPP_REENGAGEMENT, {
    patient_name: firstName(patient.patient_name),
  });

  const whatsappUrl = toWhatsAppUrl(patient.patient_phone, message);

  return (
    <div className={styles.campaignCard}>
      <div className={styles.cardHeader}>
        <div className={styles.cardPatientInfo}>
          <h3 className={styles.patientName}>{patient.patient_name}</h3>
          <span className={styles.patientMeta}>
            {isNeverTreated ? "Nunca realizou procedimento" : "Parada há mais de 60 dias"}
          </span>
        </div>

        <span className={`${styles.badge} ${styles.badgeInactive}`}>
          {isNeverTreated ? "Novo Contato" : "Inativa"}
        </span>
      </div>

      <div className={styles.messagePreview}>
        <span className={styles.messageTag}>Mensagem de Reativação:</span>
        "{message}"
      </div>

      {whatsappUrl ? (
        <a
          href={whatsappUrl}
          target="_blank"
          rel="noreferrer"
          className={styles.wppButton}
        >
          <IconWhatsApp width="16" height="16" />
          <span>Reativar no WhatsApp</span>
        </a>
      ) : (
        <button type="button" disabled className={styles.wppButtonDisabled}>
          <IconWhatsApp width="16" height="16" />
          <span>Sem telefone</span>
        </button>
      )}
    </div>
  );
}
