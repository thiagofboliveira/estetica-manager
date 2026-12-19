import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { ApiError } from "@/lib/http/client";
import { FIELD_TYPE_LABEL, type EvaluationFieldType, type EvaluationQuestion } from "./api";
import { groupBySection } from "./EvaluationFields";
import { useEvaluationForm, useEvaluationQuestionMutations } from "./hooks";
import styles from "./Evaluations.module.css";

const CHOICE: EvaluationFieldType[] = ["select", "multi_select"];

type Draft = {
  section: string;
  title: string;
  description: string;
  field_type: EvaluationFieldType;
  optionsText: string;
  is_required: boolean;
};

function toDraft(q: EvaluationQuestion | null, section: string): Draft {
  return {
    section: q?.section ?? section,
    title: q?.title ?? "",
    description: q?.description ?? "",
    field_type: q?.field_type ?? "text",
    optionsText: (q?.options ?? []).join("\n"),
    is_required: q?.is_required ?? false,
  };
}

function QuestionEditor({
  question,
  sections,
  defaultSection,
  onClose,
}: {
  question: EvaluationQuestion | null;
  sections: string[];
  defaultSection: string;
  onClose: () => void;
}) {
  const { create, update } = useEvaluationQuestionMutations();
  const [draft, setDraft] = useState<Draft>(() => toDraft(question, defaultSection));
  const [error, setError] = useState<string | null>(null);
  const saving = create.isPending || update.isPending;
  const isChoice = CHOICE.includes(draft.field_type);
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setDraft((d) => ({ ...d, [key]: value }));

  async function save() {
    setError(null);
    const options = isChoice
      ? draft.optionsText.split("\n").map((o) => o.trim()).filter(Boolean)
      : null;
    if (draft.section.trim().length < 2) return setError("Dê um nome para a seção.");
    if (draft.title.trim().length < 2) return setError("Escreva a pergunta.");
    if (isChoice && (options?.length ?? 0) < 2) return setError("Informe ao menos duas opções, uma por linha.");
    const payload = {
      section: draft.section.trim(),
      title: draft.title.trim(),
      description: draft.description.trim() || null,
      field_type: draft.field_type,
      options,
      is_required: draft.is_required,
    };
    try {
      if (question) await update.mutateAsync({ id: question.id, payload });
      else await create.mutateAsync(payload);
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar. Tente de novo.");
    }
  }

  return (
    <div className={styles.editor}>
      <div className={styles.field}>
        <label className={styles.label} htmlFor="q-section">Seção</label>
        <input id="q-section" list="q-sections" className={styles.input} value={draft.section} onChange={(e) => set("section", e.target.value)} />
        <datalist id="q-sections">{sections.map((s) => <option key={s} value={s} />)}</datalist>
      </div>
      <div className={styles.field}>
        <label className={styles.label} htmlFor="q-title">Pergunta</label>
        <input id="q-title" className={styles.input} value={draft.title} maxLength={255} onChange={(e) => set("title", e.target.value)} />
      </div>
      <div className={styles.field}>
        <label className={styles.label} htmlFor="q-desc">Dica de preenchimento <span className={styles.hint}>(opcional)</span></label>
        <input id="q-desc" className={styles.input} value={draft.description} maxLength={1000} onChange={(e) => set("description", e.target.value)} />
      </div>
      <div className={styles.field}>
        <label className={styles.label} htmlFor="q-type">Tipo de resposta</label>
        <select id="q-type" className={styles.select} value={draft.field_type} onChange={(e) => set("field_type", e.target.value as EvaluationFieldType)}>
          {(Object.keys(FIELD_TYPE_LABEL) as EvaluationFieldType[]).map((t) => (
            <option key={t} value={t}>{FIELD_TYPE_LABEL[t]}</option>
          ))}
        </select>
      </div>
      {isChoice && (
        <div className={styles.field}>
          <label className={styles.label} htmlFor="q-options">Opções <span className={styles.hint}>(uma por linha)</span></label>
          <textarea id="q-options" className={styles.textarea} value={draft.optionsText} onChange={(e) => set("optionsText", e.target.value)} />
        </div>
      )}
      <label className={styles.check}>
        <input type="checkbox" checked={draft.is_required} onChange={(e) => set("is_required", e.target.checked)} />
        Resposta obrigatória
      </label>
      {error && <div role="alert" className={styles.error}>{error}</div>}
      <div className={styles.actions}>
        <button type="button" className="tap-target" onClick={save} disabled={saving}>{saving ? "Salvando…" : "Salvar pergunta"}</button>
        <button type="button" className="button--secondary tap-target" onClick={onClose} disabled={saving}>Cancelar</button>
      </div>
    </div>
  );
}

export function EvaluationFormPage() {
  const query = useEvaluationForm(true);
  const { update, remove, reorder } = useEvaluationQuestionMutations();
  // undefined = nada aberto; null = nova pergunta; objeto = editando.
  const [editing, setEditing] = useState<EvaluationQuestion | null | undefined>(undefined);
  const [newSection, setNewSection] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);

  const sections = useMemo(() => groupBySection(query.data ?? []).map(([s]) => s), [query.data]);

  async function run(action: Promise<unknown>) {
    setActionError(null);
    try {
      await action;
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : "Não foi possível concluir. Tente de novo.");
    }
  }

  function move(all: EvaluationQuestion[], question: EvaluationQuestion, dir: -1 | 1) {
    const order = [...all];
    const from = order.findIndex((q) => q.id === question.id);
    let to = from + dir;
    while (to >= 0 && to < order.length && order[to].section !== question.section) to += dir;
    if (to < 0 || to >= order.length) return;
    [order[from], order[to]] = [order[to], order[from]];
    void run(reorder.mutateAsync(order.map((q, i) => ({ id: q.id, order_index: i }))));
  }

  function confirmDelete(q: EvaluationQuestion) {
    const msg = `Excluir a pergunta “${q.title}”? As avaliações já feitas continuam com a resposta dela.`;
    if (window.confirm(msg)) void run(remove.mutateAsync(q.id));
  }

  return (
    <div className={styles.page}>
      <div className={styles.head}>
        <div>
          <h1 className={styles.headTitle}>Ficha de avaliação</h1>
          <p className={styles.headNote}>As perguntas que aparecem na avaliação de cada paciente. Mudar aqui não altera avaliações já feitas.</p>
        </div>
        <Link to="/pacientes" className="button button--secondary tap-target">Voltar às pacientes</Link>
      </div>

      {actionError && <div role="alert" className={styles.error}>{actionError}</div>}

      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando a ficha…</p>}
        empty={<EmptyState title="A ficha está sem perguntas" tone="first-run" action={<button type="button" className="tap-target" onClick={() => setEditing(null)}>Adicionar pergunta</button>} />}
        isEmpty={(qs) => qs.length === 0 && editing === undefined}
      >
        {(questions) => (
          <>
            {groupBySection(questions).map(([section, items]) => (
              <section key={section} className={styles.card} aria-label={section}>
                <div className={styles.cardHead}>
                  <h2 className={styles.sectionTitle}>{section}</h2>
                  <button type="button" className="button--secondary tap-target" onClick={() => { setNewSection(section); setEditing(null); }}>
                    Adicionar pergunta
                  </button>
                </div>
                {items.map((q) => (
                  <div key={q.id}>
                    <div className={`${styles.qRow} ${q.is_active ? "" : styles.qOff}`}>
                      <div className={styles.qMain}>
                        <span className={styles.qTitle}>{q.title}</span>
                        <span className={styles.qMeta}>
                          {FIELD_TYPE_LABEL[q.field_type]}
                          {q.is_required && " · obrigatória"}
                          {!q.is_active && " · desativada"}
                        </span>
                      </div>
                      <div className={styles.qActions}>
                        <button type="button" className={`button--ghost ${styles.iconBtn}`} aria-label={`Subir “${q.title}”`} onClick={() => move(questions, q, -1)}>↑</button>
                        <button type="button" className={`button--ghost ${styles.iconBtn}`} aria-label={`Descer “${q.title}”`} onClick={() => move(questions, q, 1)}>↓</button>
                        <button type="button" className="button--secondary tap-target" onClick={() => setEditing(q)}>Editar</button>
                        <button
                          type="button"
                          className="button--secondary tap-target"
                          onClick={() => void run(update.mutateAsync({ id: q.id, payload: { is_active: !q.is_active } }))}
                        >
                          {q.is_active ? "Desativar" : "Ativar"}
                        </button>
                        <button type="button" className="button--danger tap-target" aria-label={`Excluir “${q.title}”`} onClick={() => confirmDelete(q)}>Excluir</button>
                      </div>
                    </div>
                    {editing?.id === q.id && (
                      <QuestionEditor question={q} sections={sections} defaultSection={section} onClose={() => setEditing(undefined)} />
                    )}
                  </div>
                ))}
              </section>
            ))}
            {editing === null && (
              <QuestionEditor question={null} sections={sections} defaultSection={newSection || sections[0] || ""} onClose={() => setEditing(undefined)} />
            )}
            <div className={styles.actions}>
              <button type="button" className="tap-target" onClick={() => { setNewSection(""); setEditing(null); }}>Adicionar pergunta em nova seção</button>
            </div>
          </>
        )}
      </AsyncBoundary>
    </div>
  );
}
