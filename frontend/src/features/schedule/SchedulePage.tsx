import { useState } from "react";
import { Link } from "react-router-dom";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { confirmDialog } from "@/ui/confirmDialog";
import { toast } from "@/ui/ToastContext";
import { formatLocalDate } from "@/lib/format/date";
import { ApiError } from "@/lib/http/client";
import type { WorkDay } from "./api";
import { useAddBlock, useDeleteBlock, useScheduleBlocks, useSetWorkHours, useWorkHours } from "./hooks";
import { partialRange, wholeDaysRange } from "./blockRange";
import styles from "./SchedulePage.module.css";

const WEEKDAYS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"];
const hm = (t: string | null) => (t ? t.slice(0, 5) : "");

const fmtRange = (startIso: string, endIso: string) => {
  const s = new Date(startIso);
  const e = new Date(endIso);
  const day = (d: Date) => d.toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit" });
  const time = (d: Date) => d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  const wholeDays = s.getHours() === 0 && s.getMinutes() === 0 && e.getHours() === 0 && e.getMinutes() === 0;
  if (wholeDays) {
    const last = new Date(e.getTime() - 1);
    return day(s) === day(last) ? `${day(s)} (dia todo)` : `${day(s)} a ${day(last)} (dia todo)`;
  }
  return day(s) === day(e) ? `${day(s)}, ${time(s)} às ${time(e)}` : `${day(s)} ${time(s)} a ${day(e)} ${time(e)}`;
};

export function SchedulePage() {
  return (
    <div className="page">
      <header className="page__header">
        <h1 className="page__title">Horários e folgas</h1>
        <p className="page__subtitle">
          Define quando você atende. O link público e a tela de horários livres só oferecem horários dentro disso.
        </p>
        <Link to="/agenda" className="button button--ghost tap-target">
          ← Voltar à agenda
        </Link>
      </header>
      <HoursSection />
      <BlocksSection />
    </div>
  );
}

function HoursSection() {
  const query = useWorkHours();
  const save = useSetWorkHours();
  // Só guarda o que a pessoa editou; enquanto não editou, mostra o que veio da API.
  const [edited, setEdited] = useState<WorkDay[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const days = edited ?? query.data?.days ?? null;

  function patch(weekday: number, change: Partial<WorkDay>) {
    setEdited((days ?? []).map((d) => (d.weekday === weekday ? { ...d, ...change } : d)));
  }

  async function submit() {
    if (!days) return;
    setError(null);
    try {
      await save.mutateAsync(days);
      toast.success("Horário salvo.");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar o horário.");
    }
  }

  return (
    <section className={styles.card} aria-label="Horário de funcionamento">
      <h2 className={styles.title}>Horário de funcionamento</h2>
      <AsyncBoundary query={query} skeleton={<p>Carregando horário…</p>} empty={<p>Sem dados.</p>} isEmpty={() => false}>
        {(data) => (
          <>
            {!data.configured && (
              <p className={styles.notice}>
                Você ainda não definiu o horário por dia: hoje vale o horário padrão da agenda em todos os dias,
                inclusive domingo. Ajuste abaixo e salve.
              </p>
            )}
            <div className={styles.days}>
              {(days ?? data.days).map((d) => (
                <div key={d.weekday} className={styles.day}>
                  <label className={styles.open}>
                    <input
                      type="checkbox"
                      checked={d.is_open}
                      onChange={(e) => patch(d.weekday, { is_open: e.target.checked })}
                    />
                    <strong>{WEEKDAYS[d.weekday]}</strong>
                  </label>
                  {d.is_open ? (
                    <div className={styles.times}>
                      <label>
                        <span>Das</span>
                        <input
                          type="time"
                          value={hm(d.start_time)}
                          onChange={(e) => patch(d.weekday, { start_time: e.target.value })}
                        />
                      </label>
                      <label>
                        <span>às</span>
                        <input
                          type="time"
                          value={hm(d.end_time)}
                          onChange={(e) => patch(d.weekday, { end_time: e.target.value })}
                        />
                      </label>
                      <label>
                        <span>Almoço de</span>
                        <input
                          type="time"
                          value={hm(d.break_start)}
                          onChange={(e) => patch(d.weekday, { break_start: e.target.value || null })}
                        />
                      </label>
                      <label>
                        <span>até</span>
                        <input
                          type="time"
                          value={hm(d.break_end)}
                          onChange={(e) => patch(d.weekday, { break_end: e.target.value || null })}
                        />
                      </label>
                    </div>
                  ) : (
                    <span className={styles.closed}>Fechado</span>
                  )}
                </div>
              ))}
            </div>
            {error && (
              <p role="alert" className="form__error">
                {error}
              </p>
            )}
            <button type="button" className="button tap-target" disabled={save.isPending} onClick={() => void submit()}>
              {save.isPending ? "Salvando…" : "Salvar horário"}
            </button>
          </>
        )}
      </AsyncBoundary>
    </section>
  );
}

function BlocksSection() {
  const query = useScheduleBlocks();
  const add = useAddBlock();
  const remove = useDeleteBlock();
  const today = formatLocalDate(new Date());
  const [from, setFrom] = useState(today);
  const [to, setTo] = useState(today);
  const [wholeDay, setWholeDay] = useState(true);
  const [startTime, setStartTime] = useState("14:00");
  const [endTime, setEndTime] = useState("16:00");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (to < from) return setError("O último dia não pode ser antes do primeiro.");
    if (!wholeDay && endTime <= startTime) return setError("O fim deve ser depois do início.");
    const range = wholeDay ? wholeDaysRange(from, to) : partialRange(from, startTime, endTime);
    try {
      await add.mutateAsync({ ...range, reason: reason.trim() || null });
      toast.success("Bloqueio criado.");
      setReason("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível criar o bloqueio.");
    }
  }

  async function handleRemove(id: string) {
    if (!(await confirmDialog("Remover este bloqueio? Os horários voltam a ser oferecidos."))) return;
    try {
      await remove.mutateAsync(id);
    } catch {
      toast.error("Não foi possível remover o bloqueio.");
    }
  }

  return (
    <section className={styles.card} aria-label="Folgas e bloqueios">
      <h2 className={styles.title}>Folgas e bloqueios</h2>
      <p className={styles.notice}>
        Feriado, folga, consulta médica: nada é oferecido nesse período. Atendimentos já marcados não são
        cancelados.
      </p>

      <form onSubmit={submit} className={styles.blockForm}>
        <label>
          <span>{wholeDay ? "De" : "Dia"}</span>
          <input
            type="date"
            value={from}
            min={today}
            onChange={(e) => {
              setFrom(e.target.value);
              if (to < e.target.value) setTo(e.target.value);
            }}
          />
        </label>
        {wholeDay && (
          <label>
            <span>Até</span>
            <input type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} />
          </label>
        )}
        <label className={styles.inline}>
          <input type="checkbox" checked={wholeDay} onChange={(e) => setWholeDay(e.target.checked)} />
          <span>Dia(s) inteiro(s)</span>
        </label>
        {!wholeDay && (
          <>
            <label>
              <span>Das</span>
              <input type="time" value={startTime} onChange={(e) => setStartTime(e.target.value)} />
            </label>
            <label>
              <span>às</span>
              <input type="time" value={endTime} onChange={(e) => setEndTime(e.target.value)} />
            </label>
          </>
        )}
        <label className={styles.wide}>
          <span>Motivo (opcional)</span>
          <input value={reason} maxLength={120} onChange={(e) => setReason(e.target.value)} placeholder="ex: Feriado, Dentista" />
        </label>
        {error && (
          <p role="alert" className="form__error">
            {error}
          </p>
        )}
        <button type="submit" className="button tap-target" disabled={add.isPending}>
          Bloquear
        </button>
      </form>

      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando bloqueios…</p>}
        empty={<p className={styles.notice}>Nenhum bloqueio futuro.</p>}
        isEmpty={(items) => items.length === 0}
      >
        {(items) => (
          <ul className={styles.blockList}>
            {items.map((b) => (
              <li key={b.id}>
                <div>
                  <strong>{fmtRange(b.starts_at, b.ends_at)}</strong>
                  {b.reason && <span className={styles.reason}> · {b.reason}</span>}
                </div>
                <button type="button" className="button button--ghost tap-target" onClick={() => void handleRemove(b.id)}>
                  Remover
                </button>
              </li>
            ))}
          </ul>
        )}
      </AsyncBoundary>
    </section>
  );
}
