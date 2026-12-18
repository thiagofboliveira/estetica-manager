import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/lib/auth/AuthContext";
import { useProcedures } from "@/features/procedures/hooks";
import { confirmDialog } from "@/ui/confirmDialog";
import { toast } from "@/ui/ToastContext";
import { IconCopy, IconEdit, IconTrash } from "@/ui/icons";
import type { Faq } from "./api";
import { useDeleteFaq, useFaqs, useReceivedQuestions, useSaveFaq, useToggleFaq } from "./hooks";
import { FAQ_SUGGESTIONS, linkWithOrigin, questionDraftFrom, whatsAppMessages } from "./messages";
import styles from "./AssistantSettingsPage.module.css";

type Draft = { id?: string; question: string; answer: string; procedure_id: string };

/** Por que a IA não respondeu (DEC-08): a dúvida ficou para a profissional. */
const AI_STATUS_LABEL: Record<string, string> = {
  sensitive: "Assunto de saúde ou reclamação: a IA não responde, ficou para você.",
  not_found: "A IA não achou no seu cadastro: ficou para você.",
  rejected: "A IA não respondeu (resposta descartada por segurança): ficou para você.",
  error: "A IA estava fora do ar: ficou para você.",
  cap_reached: "Limite de respostas do mês atingido: ficou para você.",
};

const EMPTY: Draft = { question: "", answer: "", procedure_id: "" };

const ORIGIN_LABEL: Record<string, string> = {
  whatsapp: "veio do WhatsApp",
  instagram: "veio do Instagram",
  google: "veio do Google",
  site: "veio do site",
};

function copy(text: string, what: string) {
  navigator.clipboard.writeText(text).then(
    () => toast.show(`${what} copiada.`, "success"),
    () => toast.show("Não consegui copiar. Selecione o texto e copie manualmente.", "error"),
  );
}

/** Assistente do link (fase 1): conteúdo do chat, dúvidas recebidas e como divulgar. */
export function AssistantSettingsPage() {
  const { user } = useAuth();
  const faqs = useFaqs();
  const questions = useReceivedQuestions();
  const { data: procedures = [] } = useProcedures();
  const saveFaq = useSaveFaq();
  const toggleFaq = useToggleFaq();
  const deleteFaq = useDeleteFaq();
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);

  const services = useMemo(() => procedures.filter((p) => p.type === "SERVICE" && p.is_active), [procedures]);
  const procName = (id: string | null) => services.find((p) => p.id === id)?.name;
  const existingQuestions = new Set((faqs.data ?? []).map((f) => f.question.trim().toLowerCase()));
  const suggestions = FAQ_SUGGESTIONS.filter((s) => !existingQuestions.has(s.question.toLowerCase()));
  const withoutContent = services.filter((p) => !p.description?.trim() && !p.aftercare?.trim());

  const publicUrl = user?.slug ? `${window.location.origin}/agendar/${user.slug}` : null;
  const messages = publicUrl ? whatsAppMessages(publicUrl, user?.clinic_name || user?.name || "") : null;

  const openDraft = (d: Draft) => {
    setError(null);
    setDraft(d);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft) return;
    if (draft.question.trim().length < 3 || !draft.answer.trim()) {
      setError("Escreva a pergunta e a resposta.");
      return;
    }
    try {
      await saveFaq.mutateAsync({
        id: draft.id,
        input: {
          question: draft.question.trim(),
          answer: draft.answer.trim(),
          procedure_id: draft.procedure_id || null,
        },
      });
      toast.show("Dúvida salva. Ela já aparece no chat do seu link.", "success");
      setDraft(null);
    } catch (err) {
      setError((err as Error).message || "Não consegui salvar.");
    }
  };

  const remove = async (faq: Faq) => {
    if (!(await confirmDialog(`Apagar a dúvida "${faq.question}"?`))) return;
    deleteFaq.mutate(faq.id);
  };

  return (
    <div className={styles.page}>
      <header>
        <h1 className={styles.title}>Assistente do link</h1>
        <p className={styles.subtitle}>
          O chat da sua página de agendamento responde as dúvidas mais comuns com o que você cadastrou aqui e leva a
          paciente para o agendamento. Dúvida de saúde ou do caso dela, o chat manda para o seu WhatsApp.
        </p>
      </header>

      {!publicUrl ? (
        <p className={styles.notice}>
          Você ainda não tem link de agendamento. Crie o seu em <Link to="/agenda">Agenda</Link>.
        </p>
      ) : (
        <p className={styles.notice}>
          Veja como a paciente vê:{" "}
          <a href={`/agendar/${user?.slug}`} target="_blank" rel="noopener noreferrer">
            abrir meu link ↗
          </a>
          {!user?.phone && (
            <>
              {" "}
              · Falta o seu WhatsApp: cadastre em <Link to="/agenda">Agenda → Personalizar</Link>.
            </>
          )}
        </p>
      )}

      {withoutContent.length > 0 && (
        <section className={styles.card}>
          <h2 className={styles.cardTitle}>Explique seus serviços</h2>
          <p className={styles.muted}>
            O chat mostra "como funciona", preparo e cuidados de cada serviço. Estes ainda estão sem nada:
          </p>
          <ul className={styles.inlineList}>
            {withoutContent.map((p) => (
              <li key={p.id}>
                <Link to={`/procedimentos/${p.id}`}>{p.name}</Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className={styles.card}>
        <div className={styles.cardHeader}>
          <h2 className={styles.cardTitle}>Dúvidas frequentes</h2>
          <button type="button" className="button tap-target" onClick={() => openDraft(EMPTY)}>
            + Nova dúvida
          </button>
        </div>

        {faqs.isPending ? (
          <p className={styles.muted}>Carregando…</p>
        ) : faqs.isError ? (
          <p className={styles.error}>Não consegui carregar as dúvidas. Recarregue a página.</p>
        ) : faqs.data.length === 0 ? (
          <p className={styles.muted}>Nenhuma dúvida ainda. Comece por uma das sugestões abaixo.</p>
        ) : (
          <ul className={styles.faqList}>
            {faqs.data.map((f) => (
              <li key={f.id} className={`${styles.faqItem} ${f.is_active ? "" : styles.faqInactive}`}>
                <div className={styles.faqText}>
                  <strong>{f.question}</strong>
                  <span>{f.answer}</span>
                  <small className={styles.muted}>
                    {procName(f.procedure_id) ? `Sobre ${procName(f.procedure_id)}` : "Geral"}
                    {!f.is_active && " · escondida do chat"}
                  </small>
                </div>
                <div className={styles.faqActions}>
                  <label className={styles.switch}>
                    <input
                      type="checkbox"
                      checked={f.is_active}
                      onChange={(e) => toggleFaq.mutate({ id: f.id, is_active: e.target.checked })}
                      aria-label={`Mostrar "${f.question}" no chat`}
                    />
                    <span>No chat</span>
                  </label>
                  <button
                    type="button"
                    className={styles.iconBtn}
                    aria-label={`Editar "${f.question}"`}
                    onClick={() =>
                      openDraft({ id: f.id, question: f.question, answer: f.answer, procedure_id: f.procedure_id ?? "" })
                    }
                  >
                    <IconEdit width="18" height="18" />
                  </button>
                  <button
                    type="button"
                    className={styles.iconBtn}
                    aria-label={`Apagar "${f.question}"`}
                    onClick={() => remove(f)}
                  >
                    <IconTrash width="18" height="18" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}

        {suggestions.length > 0 && (
          <div className={styles.suggestions}>
            <p className={styles.muted}>Sugestões (você revisa a resposta antes de salvar):</p>
            <div className={styles.chips}>
              {suggestions.map((s) => (
                <button
                  key={s.question}
                  type="button"
                  className={styles.chip}
                  onClick={() => openDraft({ ...EMPTY, question: s.question, answer: s.answer })}
                >
                  + {s.question}
                </button>
              ))}
            </div>
          </div>
        )}
      </section>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Dúvidas que as pacientes escreveram</h2>
        <p className={styles.muted}>
          Últimos 30 dias. Se a IA estiver ligada, você vê aqui o que ela respondeu. Transforme em dúvida frequente
          para o chat responder certo da próxima vez.
        </p>
        {questions.isPending ? (
          <p className={styles.muted}>Carregando…</p>
        ) : questions.isError ? (
          <p className={styles.error}>Não consegui carregar. Recarregue a página.</p>
        ) : questions.data.length === 0 ? (
          <p className={styles.muted}>Nenhuma dúvida escrita ainda.</p>
        ) : (
          <ul className={styles.faqList}>
            {questions.data.map((q) => (
              <li key={q.id} className={styles.faqItem}>
                <div className={styles.faqText}>
                  <span>"{q.text}"</span>
                  <small className={styles.muted}>
                    {new Date(q.created_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}
                    {q.origin && ORIGIN_LABEL[q.origin] ? ` · ${ORIGIN_LABEL[q.origin]}` : ""}
                  </small>
                  {q.status === "answered" && q.answer ? (
                    <small className={styles.aiAnswer}>
                      <strong>Respondida pela IA:</strong> {q.answer}
                    </small>
                  ) : q.status && AI_STATUS_LABEL[q.status] ? (
                    <small className={styles.muted}>{AI_STATUS_LABEL[q.status]}</small>
                  ) : null}
                </div>
                <button
                  type="button"
                  className="button button--secondary tap-target"
                  onClick={() =>
                    openDraft({ ...EMPTY, question: questionDraftFrom(q.text), answer: q.answer ?? "" })
                  }
                >
                  Virar dúvida frequente
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {messages && publicUrl && (
        <section className={styles.card}>
          <h2 className={styles.cardTitle}>Leve as pacientes para o chat</h2>
          <p className={styles.muted}>
            No WhatsApp Business: <strong>Ferramentas comerciais</strong> → <strong>Mensagem de saudação</strong> (e
            depois <strong>Mensagem de ausência</strong>) → ativar → colar o texto → salvar. A saudação vai no primeiro
            contato ou depois de 14 dias sem conversa, e só sai com o celular conectado à internet.
          </p>
          {(
            [
              ["Mensagem de saudação", messages.greeting],
              ["Mensagem de ausência", messages.away],
              ["Resposta rápida (atalho /agenda)", messages.quickReply],
            ] as const
          ).map(([label, text]) => (
            <div key={label} className={styles.messageBox}>
              <div className={styles.cardHeader}>
                <strong>{label}</strong>
                <button type="button" className="button button--secondary tap-target" onClick={() => copy(text, label)}>
                  <IconCopy width="16" height="16" /> Copiar
                </button>
              </div>
              <pre className={styles.message}>{text}</pre>
            </div>
          ))}
          <div className={styles.messageBox}>
            <div className={styles.cardHeader}>
              <strong>Link para a bio do Instagram</strong>
              <button
                type="button"
                className="button button--secondary tap-target"
                onClick={() => copy(linkWithOrigin(publicUrl, "instagram"), "Link")}
              >
                <IconCopy width="16" height="16" /> Copiar
              </button>
            </div>
            <pre className={styles.message}>{linkWithOrigin(publicUrl, "instagram")}</pre>
          </div>
        </section>
      )}

      {draft && (
        <div className={styles.backdrop} role="dialog" aria-modal="true" aria-labelledby="faq-form-title">
          <form className={styles.modal} onSubmit={submit}>
            <h2 id="faq-form-title" className={styles.cardTitle}>
              {draft.id ? "Editar dúvida" : "Nova dúvida frequente"}
            </h2>
            <label className="form__field">
              <span>Pergunta da paciente</span>
              <input
                value={draft.question}
                maxLength={200}
                onChange={(e) => setDraft({ ...draft, question: e.target.value })}
                placeholder="Ex: Aceita cartão?"
                autoFocus
              />
            </label>
            <label className="form__field">
              <span>Sua resposta</span>
              <textarea
                value={draft.answer}
                maxLength={1000}
                rows={4}
                onChange={(e) => setDraft({ ...draft, answer: e.target.value })}
                placeholder="Escreva como você responderia no WhatsApp."
              />
            </label>
            <label className="form__field">
              <span>Sobre qual serviço?</span>
              <select
                value={draft.procedure_id}
                onChange={(e) => setDraft({ ...draft, procedure_id: e.target.value })}
              >
                <option value="">Geral (vale para todos)</option>
                {services.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            {error && <p className={styles.error}>{error}</p>}
            <div className={styles.modalActions}>
              <button type="button" className="button button--secondary tap-target" onClick={() => setDraft(null)}>
                Cancelar
              </button>
              <button type="submit" className="button tap-target" disabled={saveFaq.isPending}>
                {saveFaq.isPending ? "Salvando…" : "Salvar"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
