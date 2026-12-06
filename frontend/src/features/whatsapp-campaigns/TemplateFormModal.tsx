import { useState, useRef } from "react";
import type { CampaignTemplate } from "./campaignsApi";
import { toast } from "@/ui/ToastContext";
import { IconX, IconCheck } from "@/ui/icons";
import { escapeToClose, focusModal } from "@/ui/modalA11y";
import styles from "./WhatsAppCampaignsPage.module.css";

export function TemplateFormModal({
  template,
  isOpen,
  onClose,
  onSave,
  isSaving,
}: {
  template: CampaignTemplate | null;
  isOpen: boolean;
  onClose: () => void;
  onSave: (data: { title: string; category: string; description?: string; message_text: string }) => Promise<void>;
  isSaving: boolean;
}) {
  const [title, setTitle] = useState(template?.title || "");
  const [category, setCategory] = useState(template?.category || "promos");
  const [description, setDescription] = useState(template?.description || "");
  const [messageText, setMessageText] = useState(template?.message_text || "");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  if (!isOpen) return null;

  const insertVariable = (tag: string) => {
    if (!textareaRef.current) {
      setMessageText((prev) => prev + " " + tag);
      return;
    }
    const start = textareaRef.current.selectionStart;
    const end = textareaRef.current.selectionEnd;
    const newText = messageText.substring(0, start) + tag + messageText.substring(end);
    setMessageText(newText);
    setTimeout(() => {
      if (textareaRef.current) {
        textareaRef.current.focus();
        textareaRef.current.setSelectionRange(start + tag.length, start + tag.length);
      }
    }, 0);
  };

  const previewSimulated = messageText
    .replace(/{nome}/gi, "Mariana")
    .replace(/{clinica}/gi, "nossa clínica")
    .replace(/{pontos}/gi, "150")
    .replace(/{nivel_vip}/gi, "💎 Diamante VIP");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !messageText.trim()) {
      toast.error("Por favor, preencha o título e o texto da mensagem.");
      return;
    }
    onSave({
      title: title.trim(),
      category,
      description: description.trim() || undefined,
      message_text: messageText.trim(),
    });
  };

  return (
    <div className={styles.modalOverlay} onClick={onClose} ref={focusModal} tabIndex={-1} onKeyDown={escapeToClose(onClose)}>
      <div className={styles.modalContent} role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <div className={styles.modalHeader}>
          <h2 className={styles.modalTitle}>
            {template?.id ? "Editar Modelo de Campanha" : "Criar Novo Modelo de Campanha"}
          </h2>
          <button type="button" className={styles.iconBtn} onClick={onClose}>
            <IconX width="18" height="18" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className={styles.formContainer}>
          <div className={styles.formGroup}>
            <label className={styles.formLabel}>Título do Modelo *</label>
            <input
              type="text"
              className={styles.formInput}
              placeholder="Ex: 💎 Exclusivo Clube VIP Diamante"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
            />
          </div>

          <div className={styles.formGroup}>
            <label className={styles.formLabel}>Categoria Estratégica *</label>
            <select
              className={styles.formSelect}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="promos">🔥 Promoção / Lançamento</option>
              <option value="retencao">🎯 Retenção / Manutenção</option>
              <option value="reengajamento">❄️ Reengajamento (Clientes Sumidas)</option>
              <option value="aniversario">🎂 Aniversariantes</option>
              <option value="indica">🎁 Indicação ("Traga uma Amiga")</option>
              <option value="fidelidade">🏆 Clube VIP & Fidelidade</option>
            </select>
          </div>

          <div className={styles.formGroup}>
            <label className={styles.formLabel}>Descrição / Objetivo (Opcional)</label>
            <input
              type="text"
              className={styles.formInput}
              placeholder="Ex: Disparo exclusivo para clientes VIP com saldo de pontos alto"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>

          <div className={styles.formGroup}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "6px" }}>
              <label className={styles.formLabel}>Texto da Mensagem no WhatsApp *</label>
              <div className={styles.variableChips}>
                <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>Inserir:</span>
                <button
                  type="button"
                  className={styles.varChip}
                  onClick={() => insertVariable("{nome}")}
                  title="Será substituído pelo primeiro nome da paciente"
                >
                  + {"{nome}"}
                </button>
                <button
                  type="button"
                  className={styles.varChip}
                  onClick={() => insertVariable("{clinica}")}
                  title="Será substituído pelo nome da clínica"
                >
                  + {"{clinica}"}
                </button>
                <button
                  type="button"
                  className={styles.varChip}
                  onClick={() => insertVariable("{pontos}")}
                  title="Será substituído pelo saldo de pontos do Clube VIP da paciente"
                >
                  + {"{pontos}"}
                </button>
                <button
                  type="button"
                  className={styles.varChip}
                  onClick={() => insertVariable("{nivel_vip}")}
                  title="Será substituído pela Categoria VIP (Bronze, Prata, Ouro, Diamante)"
                >
                  + {"{nivel_vip}"}
                </button>
              </div>
            </div>

            <textarea
              ref={textareaRef}
              className={styles.formTextarea}
              placeholder="Oi {nome}! Preparamos uma condição especial na clínica este mês..."
              value={messageText}
              onChange={(e) => setMessageText(e.target.value)}
              required
            />
          </div>

          {/* Live Preview Simulated */}
          <div className={styles.livePreview}>
            <span className={styles.livePreviewTitle}>Prévia Realista no WhatsApp:</span>
            <div className={styles.livePreviewBubble}>
              {previewSimulated || "O texto da mensagem aparecerá aqui conforme você digita..."}
            </div>
          </div>

          <div className={styles.modalFooter}>
            <button
              type="button"
              className={styles.secondaryCardBtn}
              onClick={onClose}
              disabled={isSaving}
            >
              Cancelar
            </button>
            <button
              type="submit"
              className={styles.newCampaignBtn}
              disabled={isSaving}
            >
              <IconCheck width="16" height="16" />
              <span>{isSaving ? "Salvando..." : "Salvar Modelo"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
