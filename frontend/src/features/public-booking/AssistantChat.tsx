import { useEffect, useRef, useState } from "react";
import { IconChat, IconX } from "@/ui/icons";
import { ApiError } from "@/lib/http/client";
import { parseOrigin } from "@/features/assistant/messages";
import { publicBookingApi, type PublicProfessionalInfo } from "./api";
import { greeting, menuOptions, reply, whatsAppLink, type ChatAction, type ChatOption } from "./chatFlow";
import styles from "./AssistantChat.module.css";

/** `automatic`: texto gerado pela IA, exibido com o rótulo "Resposta automática". */
type Bubble = { from: "assistant" | "patient"; text: string; automatic?: boolean };

type Props = {
  slug: string;
  profile: PublicProfessionalInfo;
  /** Leva para os horários: com procedimento, já no passo de data e hora. */
  onBook: (procedureId?: string) => void;
};

const MIN_QUESTION = 3;
const MAX_QUESTION = 500;

/**
 * Chat guiado da página pública (fase 1): botões com respostas do cadastro e
 * campo livre que só registra a dúvida e avisa a profissional. Sem IA ainda.
 */
export function AssistantChat({ slug, profile, onBook }: Props) {
  const [open, setOpen] = useState(false);
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [options, setOptions] = useState<ChatOption[]>([]);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [lastQuestion, setLastQuestion] = useState<string | undefined>();
  const openedRef = useRef(false);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const origin = parseOrigin(new URLSearchParams(window.location.search).get("origem"));
  const who = profile.clinic_name?.trim() || profile.name;

  const track = (name: string, extra: { detail?: string; procedure_id?: string } = {}) =>
    publicBookingApi.trackChatEvent(slug, { name, origin, ...extra });

  // Rola até o fim ao chegar resposta, ao mudar os botões e ao reabrir o chat:
  // os botões ficam no fim da conversa e não podem sumir fora da tela.
  useEffect(() => {
    if (open) endRef.current?.scrollIntoView?.({ block: "end" });
  }, [bubbles, options, open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  function start() {
    setOpen(true);
    if (openedRef.current) return;
    openedRef.current = true;
    const g = greeting(profile);
    setBubbles([{ from: "assistant", text: g.text }]);
    setOptions(g.options);
    track("assistant_opened");
  }

  // Quem chega pelo link do WhatsApp veio tirar dúvida: o chat já abre na
  // saudação. Pelos outros caminhos fica só o botão, para não atrapalhar quem
  // já sabe o que quer agendar.
  useEffect(() => {
    if (origin === "whatsapp") start();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- só ao montar
  }, []);

  const say = (patientText: string, action: ChatAction) => {
    const r = reply(action, profile);
    setBubbles((b) => [...b, { from: "patient", text: patientText }, { from: "assistant", text: r.text }]);
    setOptions(r.options);
  };

  const choose = (opt: ChatOption) => {
    const { action } = opt;
    say(opt.label, action);
    if (action.type === "book") {
      track("assistant_booking_clicked", action.procedureId ? { procedure_id: action.procedureId } : {});
      onBook(action.procedureId);
      // Se ela reabrir o chat, encontra os assuntos de novo (e não só o campo de texto).
      setOptions(menuOptions(profile));
      setOpen(false);
      return;
    }
    if (action.type === "other") {
      track("assistant_button_used", { detail: "other" });
      inputRef.current?.focus();
      return;
    }
    if (action.type === "handoff") {
      track("assistant_handoff", { detail: profile.whatsapp ? "whatsapp" : "sem_whatsapp" });
      if (profile.whatsapp) window.open(whatsAppLink(profile.whatsapp, who, lastQuestion), "_blank", "noopener");
      return;
    }
    track("assistant_button_used", {
      detail: action.type,
      ...("id" in action && action.type === "procedure" ? { procedure_id: action.id } : {}),
    });
  };

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    const question = text.trim();
    if (question.length < MIN_QUESTION || sending) return;
    setSending(true);
    setBubbles((b) => [...b, { from: "patient", text: question }]);
    setText("");
    try {
      const result = await publicBookingApi.sendQuestion(slug, question, origin);
      setLastQuestion(question);
      if (result?.answer) {
        // Resposta da IA (DEC-08): rotulada como automática, termina em agendar.
        const ai = result.answer;
        setBubbles((b) => [...b, { from: "assistant", text: ai.text, automatic: true }]);
        setOptions([
          ...(ai.can_book
            ? [
                {
                  label: "Ver horários e agendar",
                  action: ai.procedure_id ? { type: "book", procedureId: ai.procedure_id } : { type: "book" },
                  primary: true,
                } as ChatOption,
              ]
            : []),
          { label: "Ainda tenho dúvida", action: { type: "other" } },
          { label: "Ver outros assuntos", action: { type: "menu" } },
        ]);
        return;
      }
      setBubbles((b) => [
        ...b,
        {
          from: "assistant",
          text: profile.whatsapp
            ? "Anotei e avisei a profissional. Para uma resposta mais rápida, mande também no WhatsApp dela."
            : "Anotei e avisei a profissional. Ela responde assim que puder.",
        },
      ]);
      setOptions([
        ...(profile.whatsapp ? [{ label: "Mandar no WhatsApp", action: { type: "handoff" } } as ChatOption] : []),
        { label: "Ver outros assuntos", action: { type: "menu" } },
      ]);
    } catch (err) {
      const limited = err instanceof ApiError && err.status === 429;
      setBubbles((b) => [
        ...b,
        {
          from: "assistant",
          text: limited
            ? "Você já enviou várias dúvidas. Fale direto com a profissional pelo WhatsApp."
            : "Não consegui enviar agora. Tente de novo ou fale com a profissional.",
        },
      ]);
      setOptions([{ label: "Falar com a profissional", action: { type: "handoff" } }]);
    } finally {
      setSending(false);
    }
  };

  if (!open) {
    return (
      <>
        {/* Espaço no fim da página para o botão flutuante não cobrir o último conteúdo. */}
        <div className={styles.spacer} aria-hidden="true" />
        <button type="button" className={styles.launcher} onClick={start} aria-label="Abrir o chat de dúvidas">
          <span className={styles.launcherIcon}>
            <IconChat width="20" height="20" />
          </span>
          <span>Dúvidas? Fale com a assistente</span>
        </button>
      </>
    );
  }

  return (
    <section className={styles.panel} role="dialog" aria-modal="false" aria-label="Chat de dúvidas">
      <header className={styles.header}>
        <div>
          <strong>Assistente de {who}</strong>
          <small>Assistente automática. Não envie dados de saúde: dúvidas do seu caso, a profissional responde.</small>
        </div>
        <button type="button" className={styles.close} onClick={() => setOpen(false)} aria-label="Fechar o chat">
          <IconX width="22" height="22" />
        </button>
      </header>

      <div className={styles.messages} aria-live="polite">
        {bubbles.map((b, i) => (
          <p key={i} className={b.from === "assistant" ? styles.fromAssistant : styles.fromPatient}>
            {b.automatic && <small className={styles.automatic}>Resposta automática</small>}
            {b.text}
          </p>
        ))}
        {options.length > 0 && (
          <div className={styles.options}>
            {options.map((o) => (
              <button
                key={`${o.label}-${o.action.type}`}
                type="button"
                className={o.primary ? `${styles.option} ${styles.optionPrimary}` : styles.option}
                onClick={() => choose(o)}
              >
                {o.label}
              </button>
            ))}
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form className={styles.inputRow} onSubmit={send}>
        <input
          ref={inputRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={MAX_QUESTION}
          placeholder="Não achou? Escreva sua dúvida"
          aria-label="Escreva sua dúvida"
          disabled={sending}
        />
        <button type="submit" disabled={sending || text.trim().length < MIN_QUESTION}>
          {sending ? "…" : "Enviar"}
        </button>
      </form>
    </section>
  );
}
