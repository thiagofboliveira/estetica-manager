import { Link } from "react-router-dom";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { confirmDialog } from "@/ui/confirmDialog";
import { toast } from "@/ui/ToastContext";
import { formatPhoneBR } from "@/lib/format/phone";
import { formatIsoDate } from "@/lib/format/date";
import { useDuplicateGroups, useMergePatients } from "./hooks";

/** Cadastros com o mesmo telefone. Pode ser duplicidade de verdade ou uma família: a escolha é dela. */
export function DuplicatePatientsPage() {
  const query = useDuplicateGroups();
  const merge = useMergePatients();

  async function keep(primary: { id: string; name: string }, other: { id: string; name: string }) {
    const ok = await confirmDialog(
      `Manter "${primary.name}" e juntar "${other.name}" nela? Vendas, reservas, fichas, fotos e pontos de "${other.name}" ` +
        `passam para "${primary.name}". O cadastro de "${other.name}" fica desativado. Não dá para desfazer.`,
    );
    if (!ok) return;
    try {
      const res = await merge.mutateAsync({ primaryId: primary.id, duplicateId: other.id });
      const total = Object.values(res.moved).reduce((a, b) => a + b, 0);
      toast.success(`Cadastros juntados. ${total} registro${total === 1 ? "" : "s"} movido${total === 1 ? "" : "s"}.`);
    } catch {
      toast.error("Não foi possível juntar os cadastros.");
    }
  }

  return (
    <div className="page">
      <header className="page__header">
        <h1>Possíveis duplicadas</h1>
        <Link to="/pacientes" className="button button--ghost tap-target">
          ← Pacientes
        </Link>
      </header>
      <p style={{ color: "var(--text-muted)", fontSize: 13.5 }}>
        Cadastros ativos com o <strong>mesmo telefone</strong>. Pode ser a mesma pessoa cadastrada duas vezes ou
        pessoas da mesma família: só junte se for a mesma pessoa.
      </p>

      <AsyncBoundary
        query={query}
        skeleton={<p>Procurando duplicadas…</p>}
        empty={<EmptyState tone="good" title="Nenhuma duplicada" body="Nenhum telefone aparece em mais de um cadastro." />}
        isEmpty={(groups) => groups.length === 0}
      >
        {(groups) => (
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            {groups.map((g) => (
              <section
                key={g.phone}
                style={{ border: "1px solid var(--border)", borderRadius: 12, padding: 14, background: "var(--bg-card)" }}
              >
                <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>{formatPhoneBR(g.phone)}</h2>
                <ul className="list">
                  {g.patients.map((p) => (
                    <li key={p.id} className="list__item" style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
                      <div style={{ display: "flex", flexDirection: "column" }}>
                        <Link to={`/pacientes/${p.id}`} className="list__item-title">
                          {p.name}
                        </Link>
                        <span className="list__item-note">
                          {p.sales_count} venda{p.sales_count === 1 ? "" : "s"} · cadastrada em{" "}
                          {formatIsoDate(p.created_at.slice(0, 10))}
                        </span>
                      </div>
                      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                        {g.patients
                          .filter((o) => o.id !== p.id)
                          .map((o) => (
                            <button
                              key={o.id}
                              type="button"
                              className="button button--secondary tap-target"
                              disabled={merge.isPending}
                              onClick={() => void keep(p, o)}
                            >
                              Manter esta e juntar "{o.name}"
                            </button>
                          ))}
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        )}
      </AsyncBoundary>
    </div>
  );
}
