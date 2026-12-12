import type { PatientBirthday } from "./campaignsApi";
import { IconWhatsApp } from "@/ui/icons";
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
          title={
            item.patient_phone
              ? "A cliente não autorizou contato por WhatsApp"
              : "Cadastre o telefone no prontuário para habilitar o WhatsApp"
          }
        >
          <IconWhatsApp width="16" height="16" />
          <span>{item.patient_phone ? "Sem consentimento de WhatsApp" : "Telefone não cadastrado"}</span>
        </button>
      )}
    </div>
  );
}
