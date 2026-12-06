import { useState, useMemo } from "react";
import type { CampaignTemplate } from "./campaignsApi";
import { usePatients } from "@/features/patients/hooks";
import type { Patient } from "@/features/patients/api";
import { IconWhatsApp, IconX } from "@/ui/icons";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import { escapeToClose, focusModal } from "@/ui/modalA11y";
import styles from "./WhatsAppCampaignsPage.module.css";

export function DispatchCampaignModal({
  template,
  onClose,
}: {
  template: CampaignTemplate;
  onClose: () => void;
}) {
  const [search, setSearch] = useState("");
  const [selectedVipTier, setSelectedVipTier] = useState<string>("ALL");
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null);
  const patientsQuery = usePatients(search);
  const rawPatients = patientsQuery.data ?? [];

  const patients = useMemo(() => {
    if (selectedVipTier === "ALL") return rawPatients;
    if (selectedVipTier === "WITH_POINTS") {
      return rawPatients.filter((p) => (p.loyalty_points || 0) > 0);
    }
    return rawPatients.filter((p) => (p.vip_tier || "BRONZE") === selectedVipTier);
  }, [rawPatients, selectedVipTier]);

  const firstName = selectedPatient
    ? selectedPatient.name.trim().split(" ")[0]
    : "Mariana";

  const vipTierName =
    selectedPatient?.vip_tier === "DIAMOND"
      ? "Diamante VIP"
      : selectedPatient?.vip_tier === "GOLD"
      ? "Ouro"
      : selectedPatient?.vip_tier === "SILVER"
      ? "Prata"
      : "Bronze";

  const personalizedMessage = template.message_text
    .replace(/{nome}/gi, firstName)
    .replace(/{clinica}/gi, "nossa clínica")
    .replace(/{pontos}/gi, String(selectedPatient?.loyalty_points || 0))
    .replace(/{nivel_vip}/gi, vipTierName);

  const whatsappUrl = toWhatsAppUrl(selectedPatient?.phone, personalizedMessage);

  return (
    <div className={styles.modalOverlay} onClick={onClose} ref={focusModal} tabIndex={-1} onKeyDown={escapeToClose(onClose)}>
      <div className={styles.modalContent} role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <div className={styles.modalHeader}>
          <div>
            <h2 className={styles.modalTitle}>Disparar Campanha para Paciente</h2>
            <span style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>
              Modelo: {template.title}
            </span>
          </div>
          <button type="button" className={styles.iconBtn} onClick={onClose}>
            <IconX width="18" height="18" />
          </button>
        </div>

        {/* Filtro de Categoria VIP */}
        <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "4px" }}>
          <button
            type="button"
            className={`${styles.categoryTab} ${selectedVipTier === "ALL" ? styles.categoryTabActive : ""}`}
            onClick={() => setSelectedVipTier("ALL")}
            style={{ fontSize: "11px", padding: "4px 8px" }}
          >
            Todas ({rawPatients.length})
          </button>
          <button
            type="button"
            className={`${styles.categoryTab} ${selectedVipTier === "DIAMOND" ? styles.categoryTabActive : ""}`}
            onClick={() => setSelectedVipTier("DIAMOND")}
            style={{ fontSize: "11px", padding: "4px 8px" }}
          >
            💎 Diamante
          </button>
          <button
            type="button"
            className={`${styles.categoryTab} ${selectedVipTier === "GOLD" ? styles.categoryTabActive : ""}`}
            onClick={() => setSelectedVipTier("GOLD")}
            style={{ fontSize: "11px", padding: "4px 8px" }}
          >
            🥇 Ouro
          </button>
          <button
            type="button"
            className={`${styles.categoryTab} ${selectedVipTier === "SILVER" ? styles.categoryTabActive : ""}`}
            onClick={() => setSelectedVipTier("SILVER")}
            style={{ fontSize: "11px", padding: "4px 8px" }}
          >
            🥈 Prata
          </button>
          <button
            type="button"
            className={`${styles.categoryTab} ${selectedVipTier === "WITH_POINTS" ? styles.categoryTabActive : ""}`}
            onClick={() => setSelectedVipTier("WITH_POINTS")}
            style={{ fontSize: "11px", padding: "4px 8px" }}
          >
            ⭐ Com Pontos &gt; 0
          </button>
        </div>

        <div className={styles.formGroup}>
          <label className={styles.formLabel}>Buscar Paciente:</label>
          <input
            type="text"
            className={styles.formInput}
            placeholder="Digite o nome ou telefone da paciente..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div className={styles.patientSelectList}>
          {patients.length === 0 ? (
            <div style={{ padding: "16px", textAlign: "center", color: "var(--text-muted)", fontSize: "13px" }}>
              Nenhuma paciente encontrada com o filtro selecionado.
            </div>
          ) : (
            patients.map((p) => (
              <div
                key={p.id}
                className={`${styles.patientSelectItem} ${
                  selectedPatient?.id === p.id ? styles.patientSelectItemActive : ""
                }`}
                onClick={() => setSelectedPatient(p)}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: "13.5px", color: "var(--text-h)", display: "flex", alignItems: "center", gap: "8px" }}>
                    <span>{p.name}</span>
                    {p.vip_tier && (
                      <span
                        style={{
                          fontSize: "10.5px",
                          fontWeight: 700,
                          padding: "1px 6px",
                          borderRadius: "10px",
                          background:
                            p.vip_tier === "DIAMOND"
                              ? "#eef3ef"
                              : p.vip_tier === "GOLD"
                              ? "#fef9c3"
                              : p.vip_tier === "SILVER"
                              ? "#f3efe9"
                              : "#f6ecd5",
                          color:
                            p.vip_tier === "DIAMOND"
                              ? "#0369a1"
                              : p.vip_tier === "GOLD"
                              ? "#854d0e"
                              : p.vip_tier === "SILVER"
                              ? "#4a443d"
                              : "#8a5a14",
                        }}
                      >
                        {p.vip_tier === "DIAMOND"
                          ? "💎 Diamante"
                          : p.vip_tier === "GOLD"
                          ? "🥇 Ouro"
                          : p.vip_tier === "SILVER"
                          ? "🥈 Prata"
                          : "🥉 Bronze"}
                      </span>
                    )}
                    {p.loyalty_points ? (
                      <span style={{ fontSize: "11px", color: "#4a6b57", fontWeight: 700 }}>
                        {p.loyalty_points} pts
                      </span>
                    ) : null}
                  </div>
                  <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                    {p.phone || "Sem telefone cadastrado"}
                  </div>
                </div>
                {selectedPatient?.id === p.id && (
                  <span style={{ color: "var(--accent)", fontSize: "12px", fontWeight: 700 }}>
                    ✓ Selecionada
                  </span>
                )}
              </div>
            ))
          )}
        </div>

        <div className={styles.livePreview}>
          <span className={styles.livePreviewTitle}>
            Mensagem Personalizada {selectedPatient ? `para ${selectedPatient.name}` : ""}:
          </span>
          <div className={styles.livePreviewBubble}>
            {personalizedMessage}
          </div>
        </div>

        <div className={styles.modalFooter}>
          <button type="button" className={styles.secondaryCardBtn} onClick={onClose}>
            Fechar
          </button>
          {whatsappUrl ? (
            <a
              href={whatsappUrl}
              target="_blank"
              rel="noreferrer"
              className={styles.wppButton}
              style={{ width: "auto" }}
            >
              <IconWhatsApp width="16" height="16" />
              <span>Abrir WhatsApp com Mensagem</span>
            </a>
          ) : (
            <button
              type="button"
              disabled
              className={styles.wppButtonDisabled}
              style={{ width: "auto" }}
            >
              <IconWhatsApp width="16" height="16" />
              <span>
                {selectedPatient
                  ? "Paciente sem telefone válido"
                  : "Selecione uma paciente"}
              </span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
