import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "@/ui/ToastContext";
import { IconClipboard, IconWhatsApp } from "@/ui/icons";
import { escapeToClose, focusModal } from "@/ui/modalA11y";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import { useGenerateSubmissionToken } from "@/features/anamnesis/hooks";
import type { AgendaItem } from "./api";
import { anamnesisAction, anamnesisInviteMessage, confirmationAction } from "./contactActions";
import styles from "./AgendaContactActions.module.css";

async function copy(text: string, ok: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast.success(ok);
  } catch {
    toast.error("Não consegui copiar. Selecione e copie manualmente.");
  }
}

/**
 * Ao lado de Cobrar/Remarcar/Cancelar: pedir confirmação (ou lembrar) pelo WhatsApp e abrir a
 * anamnese — ver a ficha preenchida, ou preencher agora / mandar o link para a cliente.
 */
export function AgendaContactActions({ item, buttonClass }: { item: AgendaItem; buttonClass: string }) {
  const [anamnesisOpen, setAnamnesisOpen] = useState(false);
  const confirm = confirmationAction(item);
  const anamnesis = anamnesisAction(item);

  return (
    <>
      {confirm?.kind === "whatsapp" && (
        <a href={confirm.url} target="_blank" rel="noopener noreferrer" className={buttonClass}>
          <IconWhatsApp width="14" height="14" />
          <span>{confirm.label}</span>
        </a>
      )}
      {confirm?.kind === "copy" && (
        <button
          type="button"
          className={buttonClass}
          onClick={() => void copy(confirm.message, "Mensagem copiada! Cole no WhatsApp da cliente.")}
          title="A cliente não autorizou WhatsApp ou não tem telefone: copie e envie como preferir"
        >
          <IconWhatsApp width="14" height="14" />
          <span>{confirm.label}</span>
        </button>
      )}

      {anamnesis.kind === "view" ? (
        <Link to={anamnesis.to} className={buttonClass}>
          <IconClipboard width="14" height="14" />
          <span>Ver anamnese</span>
        </Link>
      ) : (
        <button type="button" className={buttonClass} onClick={() => setAnamnesisOpen(true)}>
          <IconClipboard width="14" height="14" />
          <span>Anamnese</span>
        </button>
      )}

      {anamnesisOpen && <AnamnesisLinkModal item={item} onClose={() => setAnamnesisOpen(false)} />}
    </>
  );
}

function AnamnesisLinkModal({ item, onClose }: { item: AgendaItem; onClose: () => void }) {
  const generate = useGenerateSubmissionToken();
  const [url, setUrl] = useState<string | null>(null);

  async function ensureLink(): Promise<string | null> {
    if (url) return url;
    try {
      const res = await generate.mutateAsync({
        patient_id: item.patient_id ?? undefined,
        booking_id: item.type === "BOOKING" ? item.id : undefined,
        patient_name: item.patient_name,
        patient_phone: item.patient_phone ?? undefined,
      });
      const link = `${window.location.origin}/anamnese/${res.public_token}`;
      setUrl(link);
      return link;
    } catch {
      toast.error("Não consegui gerar o link da anamnese. Tente de novo.");
      return null;
    }
  }

  const waUrl = url && item.consent_whatsapp ? toWhatsAppUrl(item.patient_phone, anamnesisInviteMessage(item.patient_name, url)) : null;

  return (
    <div className={styles.overlay} onClick={onClose} ref={focusModal} tabIndex={-1} onKeyDown={escapeToClose(onClose)}>
      <div
        className={styles.modal}
        role="dialog"
        aria-modal="true"
        aria-labelledby="anamnesis-link-title"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="anamnesis-link-title" className={styles.title}>
          Anamnese de {item.patient_name.trim().split(/\s+/)[0]}
        </h2>
        <p className={styles.text}>Ela ainda não preencheu a ficha. Você pode preencher junto com ela agora ou mandar o link.</p>

        {!url ? (
          <button
            type="button"
            className="button tap-target"
            onClick={() => void ensureLink()}
            disabled={generate.isPending}
          >
            {generate.isPending ? "Gerando o link…" : "Gerar link da ficha"}
          </button>
        ) : (
          <div className={styles.actions}>
            <a href={url} target="_blank" rel="noopener noreferrer" className="button tap-target">
              📝 Preencher agora neste aparelho
            </a>
            {waUrl ? (
              <a href={waUrl} target="_blank" rel="noopener noreferrer" className="button button--secondary tap-target">
                <IconWhatsApp width="14" height="14" /> Enviar link no WhatsApp
              </a>
            ) : null}
            <button
              type="button"
              className="button button--ghost tap-target"
              onClick={() => void copy(anamnesisInviteMessage(item.patient_name, url), "Mensagem com o link copiada!")}
            >
              Copiar mensagem com o link
            </button>
            {!item.consent_whatsapp && (
              <p className={styles.hint}>Ela não autorizou mensagens no WhatsApp: copie e envie como preferir.</p>
            )}
          </div>
        )}

        <button type="button" className={`button button--ghost tap-target ${styles.close}`} onClick={onClose}>
          Fechar
        </button>
      </div>
    </div>
  );
}
