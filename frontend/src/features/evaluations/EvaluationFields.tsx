import type { AnswerValue, EvaluationQuestion } from "./api";
import styles from "./Evaluations.module.css";

export type Values = Record<string, AnswerValue>;

export function groupBySection<T extends { section: string }>(items: T[]): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const item of items) groups.set(item.section, [...(groups.get(item.section) ?? []), item]);
  return [...groups.entries()];
}

function toggle(list: string[], option: string): string[] {
  return list.includes(option) ? list.filter((o) => o !== option) : [...list, option];
}

function Field({
  question,
  value,
  onChange,
}: {
  question: EvaluationQuestion;
  value: AnswerValue | undefined;
  onChange: (v: AnswerValue) => void;
}) {
  const id = `ev-${question.id}`;
  const text = typeof value === "string" ? value : "";
  const list = Array.isArray(value) ? value : [];

  let control;
  if (question.field_type === "long_text") {
    control = (
      <textarea id={id} className={styles.textarea} value={text} maxLength={4000} onChange={(e) => onChange(e.target.value)} />
    );
  } else if (question.field_type === "text") {
    control = (
      <input id={id} className={styles.input} value={text} maxLength={4000} onChange={(e) => onChange(e.target.value)} />
    );
  } else {
    const options =
      question.field_type === "yes_no"
        ? [
            { value: "yes", label: "Sim" },
            { value: "no", label: "Não" },
          ]
        : (question.options ?? []).map((o) => ({ value: o, label: o }));
    const multi = question.field_type === "multi_select";
    control = (
      <div className={styles.chips} role={multi ? "group" : "radiogroup"} aria-labelledby={`${id}-label`}>
        {options.map((o) => {
          const checked = multi ? list.includes(o.value) : text === o.value;
          return (
            <label key={o.value} className={styles.chip}>
              <input
                type={multi ? "checkbox" : "radio"}
                name={id}
                checked={checked}
                // Rádio não se desmarca sozinho: tocar de novo na opção marcada limpa a resposta.
                onChange={() => onChange(multi ? toggle(list, o.value) : o.value)}
                onClick={() => !multi && checked && onChange("")}
              />
              <span>{o.label}</span>
            </label>
          );
        })}
      </div>
    );
  }

  return (
    <div className={styles.field}>
      <label className={styles.label} id={`${id}-label`} htmlFor={id}>
        {question.title}
        {question.is_required && " *"}
        {question.description && <span className={styles.hint}> — {question.description}</span>}
      </label>
      {control}
    </div>
  );
}

export function EvaluationFields({
  questions,
  values,
  onChange,
}: {
  questions: EvaluationQuestion[];
  values: Values;
  onChange: (questionId: string, value: AnswerValue) => void;
}) {
  return (
    <>
      {groupBySection(questions).map(([section, items]) => (
        <section key={section} className={styles.section} aria-label={section}>
          <h4 className={styles.sectionTitle}>{section}</h4>
          {items.map((q) => (
            <Field key={q.id} question={q} value={values[q.id]} onChange={(v) => onChange(q.id, v)} />
          ))}
        </section>
      ))}
    </>
  );
}
