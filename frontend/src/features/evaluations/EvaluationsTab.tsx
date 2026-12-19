import { useState } from "react";
import { Link } from "react-router-dom";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { ApiError } from "@/lib/http/client";
import type { Evaluation, AnswerValue } from "./api";
import { EvaluationFields, groupBySection, type Values } from "./EvaluationFields";
import { useEvaluationForm, useEvaluationMutations, usePatientEvaluations } from "./hooks";
import styles from "./Evaluations.module.css";

function todayInput(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function dateToInput(iso: string): string {
  const d = new Date(iso);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

// Meio-dia local: evita que o fuso empurre a data para o dia anterior ou seguinte.
function inputToIso(day: string): string {
  return new Date(`${day}T12:00:00`).toISOString();
}

function show(value: AnswerValue): string {
  if (Array.isArray(value)) return value.join(", ");
  return value === "yes" ? "Sim" : value === "no" ? "Não" : value;
}

function EvaluationEditor({
  patientId,
  evaluation,
  onDone,
}: {
  patientId: string;
  evaluation: Evaluation | null;
  onDone: () => void;
}) {
  const formQuery = useEvaluationForm();
  const { create, update } = useEvaluationMutations(patientId);
  const [day, setDay] = useState(evaluation ? dateToInput(evaluation.evaluated_at) : todayInput());
  const [values, setValues] = useState<Values>(() =>
    Object.fromEntries((evaluation?.answers ?? []).map((a) => [a.question_id, a.value])),
  );
  const [error, setError] = useState<string | null>(null);
  const saving = create.isPending || update.isPending;

  async function save() {
    setError(null);
    const answers: Record<string, AnswerValue> = {};
    for (const [id, v] of Object.entries(values)) {
      if (Array.isArray(v) ? v.length > 0 : v.trim() !== "") answers[id] = v;
    }
    try {
      if (evaluation) {
        await update.mutateAsync({ id: evaluation.id, evaluated_at: inputToIso(day), answers });
      } else {
        await create.mutateAsync({ evaluated_at: inputToIso(day), answers });
      }
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar. Tente de novo.");
    }
  }

  return (
    <div className={styles.card}>
      <div className={styles.field}>
        <label className={styles.label} htmlFor="ev-date">Data da avaliação</label>
        <input id="ev-date" type="date" className={styles.input} value={day} max={todayInput()} onChange={(e) => setDay(e.target.value)} />
      </div>
      <AsyncBoundary
        query={formQuery}
        skeleton={<p>Carregando a ficha…</p>}
        empty={<EmptyState title="A ficha está sem perguntas" body="Adicione perguntas em “Editar ficha”." tone="first-run" />}
        isEmpty={(qs) => qs.length === 0}
      >
        {(questions) => (
          <EvaluationFields questions={questions} values={values} onChange={(id, v) => setValues((cur) => ({ ...cur, [id]: v }))} />
        )}
      </AsyncBoundary>
      {error && <div role="alert" className={styles.error}>{error}</div>}
      <div className={styles.formActions}>
        <button type="button" className="tap-target" onClick={save} disabled={saving || !day}>
          {saving ? "Salvando…" : "Salvar avaliação"}
        </button>
        <button type="button" className="button--secondary tap-target" onClick={onDone} disabled={saving}>
          Cancelar
        </button>
      </div>
    </div>
  );
}

function EvaluationCard({
  evaluation,
  onEdit,
  onDelete,
}: {
  evaluation: Evaluation;
  onEdit: () => void;
  onDelete: () => void;
}) {
  return (
    <article className={styles.card}>
      <div className={styles.cardHead}>
        <span className={styles.date}>{new Date(evaluation.evaluated_at).toLocaleDateString("pt-BR")}</span>
        <div className={styles.actions}>
          <button type="button" className="button--secondary tap-target" onClick={onEdit}>Editar</button>
          <button type="button" className="button--danger tap-target" onClick={onDelete}>Excluir</button>
        </div>
      </div>
      {evaluation.answers.length === 0 && <p className={styles.headNote}>Avaliação sem respostas.</p>}
      {groupBySection(evaluation.answers).map(([section, items]) => (
        <section key={section} className={styles.section} aria-label={section}>
          <h4 className={styles.sectionTitle}>{section}</h4>
          {items.map((a) => (
            <div key={a.question_id} className={styles.answer}>
              <span className={styles.answerLabel}>{a.title}</span>
              <p className={styles.answerValue}>{show(a.value)}</p>
            </div>
          ))}
        </section>
      ))}
    </article>
  );
}

export function EvaluationsTab({ patientId }: { patientId: string }) {
  const query = usePatientEvaluations(patientId);
  const { remove } = useEvaluationMutations(patientId);
  // undefined = lista; null = nova; Evaluation = editando.
  const [editing, setEditing] = useState<Evaluation | null | undefined>(undefined);

  function confirmDelete(ev: Evaluation) {
    const day = new Date(ev.evaluated_at).toLocaleDateString("pt-BR");
    if (window.confirm(`Excluir a avaliação de ${day}? Isso não pode ser desfeito.`)) remove.mutate(ev.id);
  }

  if (editing !== undefined) {
    return (
      <div className={styles.tab}>
        <EvaluationEditor patientId={patientId} evaluation={editing} onDone={() => setEditing(undefined)} />
      </div>
    );
  }

  return (
    <div className={styles.tab}>
      <div className={styles.head}>
        <div>
          <h3 className={styles.headTitle}>Avaliações</h3>
          <p className={styles.headNote}>Uma por consulta, guardadas por data. Dado de saúde: só você vê.</p>
        </div>
        <div className={styles.links}>
          <Link to="/ficha-avaliacao" className="button button--secondary tap-target">Editar ficha</Link>
          <button type="button" className="tap-target" onClick={() => setEditing(null)}>Nova avaliação</button>
        </div>
      </div>
      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando avaliações…</p>}
        empty={
          <EmptyState
            title="Nenhuma avaliação desta paciente ainda"
            body="Registre a pele, o plano de sessões e o home care na consulta; na próxima, é só comparar."
            tone="first-run"
          />
        }
        isEmpty={(items) => items.length === 0}
      >
        {(items) => (
          <>
            {items.map((ev) => (
              <EvaluationCard key={ev.id} evaluation={ev} onEdit={() => setEditing(ev)} onDelete={() => confirmDelete(ev)} />
            ))}
          </>
        )}
      </AsyncBoundary>
      {remove.isError && <div role="alert" className={styles.error}>Não foi possível excluir. Tente de novo.</div>}
    </div>
  );
}
