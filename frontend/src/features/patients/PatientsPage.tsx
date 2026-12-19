import { formatPhoneBR } from "@/lib/format/phone";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { useDebouncedValue } from "@/lib/hooks/useDebouncedValue";
import type { Gender } from "./api";
import { useDuplicateGroups, usePatientsPage } from "./hooks";
import { usePageParam } from "@/lib/hooks/usePageParam";
import { Pagination } from "@/ui/Pagination";
import { isClinicAdmin } from "@/features/clinic-management/useClinicScope";
import { useAuth } from "@/lib/auth/AuthContext";
import { useFeatureEnabled } from "@/features/plan-features/usePlanFeatures";

const PAGE_SIZE = 20;

const GENDER_OPTIONS: { value: Gender; label: string }[] = [
  { value: "FEMALE", label: "Feminino" },
  { value: "MALE", label: "Masculino" },
  { value: "OTHER", label: "Outro" },
  { value: "UNDISCLOSED", label: "Prefere não dizer" },
];

// Três estados por filtro: indefinido (sem filtro), true, false.
type TriState = boolean | undefined;

function nextTriState(current: TriState): TriState {
  if (current === undefined) return true;
  if (current === true) return false;
  return undefined;
}

export function PatientsPage() {
  const [search, setSearch] = useState("");
  const debounced = useDebouncedValue(search, 300);
  const [gender, setGender] = useState<Gender | "">("");
  const vipEnabled = useFeatureEnabled("vip_club");
  const [vipTier, setVipTier] = useState<string>("");
  const [hasUpcomingBooking, setHasUpcomingBooking] = useState<TriState>(undefined);
  const [hasCompletedTreatment, setHasCompletedTreatment] = useState<TriState>(undefined);

  // Página na URL; trocar qualquer filtro volta para a 1.
  const [page, setPage] = usePageParam(
    JSON.stringify([debounced, gender, vipTier, hasUpcomingBooking, hasCompletedTreatment]),
  );

  const hasActiveFilters =
    Boolean(search) ||
    Boolean(gender) ||
    Boolean(vipTier) ||
    hasUpcomingBooking !== undefined ||
    hasCompletedTreatment !== undefined;

  const query = usePatientsPage(
    {
      search: debounced || undefined,
      gender: gender || undefined,
      vip_tier: vipTier || undefined,
      has_upcoming_booking: hasUpcomingBooking,
      has_completed_treatment: hasCompletedTreatment,
    },
    page,
    PAGE_SIZE,
  );
  const navigate = useNavigate();
  const duplicates = useDuplicateGroups();
  const { user } = useAuth();

  return (
    <div className="page">
      <header className="page__header">
        <h1>Pacientes</h1>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button className="tap-target button--ghost" onClick={() => navigate("importar")}>
            Importar
          </button>
          <button className="tap-target" onClick={() => navigate("novo")}>
            + Nova
          </button>
        </div>
      </header>

      {/* Início e Agenda podem mostrar a clínica inteira; o cadastro de pacientes é de cada conta. */}
      {isClinicAdmin(user) && (
        <p style={{ margin: "0 0 12px", fontSize: 13.5, color: "var(--text-muted)" }}>
          Pacientes da sua conta. As de outras profissionais da clínica ficam na conta de cada uma.
        </p>
      )}

      {duplicates.data && duplicates.data.length > 0 && (
        <p
          role="note"
          style={{ margin: "0 0 12px", padding: "10px 12px", borderRadius: 10, background: "#fbf6e9", border: "1px solid #f0dcae", color: "#8a5a14", fontSize: 13.5 }}
        >
          {duplicates.data.length} telefone{duplicates.data.length === 1 ? "" : "s"} em mais de um cadastro.{" "}
          <Link to="/pacientes/duplicadas">Ver possíveis duplicadas</Link>
        </p>
      )}

      <input
        type="search"
        placeholder="Buscar por nome ou telefone…"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        aria-label="Buscar paciente"
        className="page__search"
      />

      <div className="filters-bar">
        <select
          value={gender}
          onChange={(e) => setGender(e.target.value as Gender | "")}
          aria-label="Filtrar por sexo"
        >
          <option value="">Sexo: todos</option>
          {GENDER_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>

        {vipEnabled && (
        <select
          value={vipTier}
          onChange={(e) => setVipTier(e.target.value)}
          aria-label="Filtrar por Categoria VIP"
        >
          <option value="">Categoria VIP: todas</option>
          <option value="BRONZE">Bronze</option>
          <option value="SILVER">Prata</option>
          <option value="GOLD">Ouro</option>
          <option value="DIAMOND">Diamante VIP</option>
        </select>
        )}

        <button
          type="button"
          className={
            hasUpcomingBooking !== undefined
              ? "filters-bar__toggle filters-bar__toggle--active"
              : "filters-bar__toggle"
          }
          onClick={() => setHasUpcomingBooking((v) => nextTriState(v))}
          aria-pressed={hasUpcomingBooking !== undefined}
        >
          Tem agendamento{hasUpcomingBooking === true ? ": sim" : hasUpcomingBooking === false ? ": não" : ""}
        </button>

        <button
          type="button"
          className={
            hasCompletedTreatment !== undefined
              ? "filters-bar__toggle filters-bar__toggle--active"
              : "filters-bar__toggle"
          }
          onClick={() => setHasCompletedTreatment((v) => nextTriState(v))}
          aria-pressed={hasCompletedTreatment !== undefined}
        >
          ✓ Já tratou{hasCompletedTreatment === true ? ": sim" : hasCompletedTreatment === false ? ": não" : ""}
        </button>
      </div>

      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando…</p>}
        empty={
          <EmptyState
            tone={hasActiveFilters ? "filtered" : "first-run"}
            title={hasActiveFilters ? "Nenhuma paciente encontrada" : "Nenhuma paciente cadastrada ainda"}
            body={
              hasActiveFilters
                ? "Tenta outro nome, telefone ou ajuste os filtros."
                : "Cadastre a primeira paciente para começar."
            }
          />
        }
        isEmpty={(data) => data.items.length === 0}
      >
        {(result) => {

          return (
            <>
              <ul className="list">
                {result.items.map((p) => (
                  <li key={p.id} className="list__item">
                    <button className="list__item-btn tap-target" onClick={() => navigate(p.id)}>
                      <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                        <span className="list__item-title">{p.name}</span>
                        {vipEnabled && p.vip_tier && (
                          <span
                            style={{
                              fontSize: "0.72rem",
                              fontWeight: 700,
                              padding: "2px 7px",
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
                              ? "Diamante"
                              : p.vip_tier === "GOLD"
                              ? "Ouro"
                              : p.vip_tier === "SILVER"
                              ? "Prata"
                              : "Bronze"}
                          </span>
                        )}
                        {vipEnabled && p.loyalty_points ? (
                          <span style={{ fontSize: "0.76rem", color: "#2e4d3f", fontWeight: 700 }}>
                            {p.loyalty_points} pts
                          </span>
                        ) : null}
                      </div>
                      {p.phone && <span className="list__item-sub">{formatPhoneBR(p.phone)}</span>}
                    </button>
                  </li>
                ))}
              </ul>

              <Pagination
                page={page}
                pageSize={result.page_size}
                totalCount={result.total_count}
                onPageChange={setPage}
                noun={["paciente", "pacientes"]}
                ariaLabel="Páginas de pacientes"
              />
            </>
          );
        }}
      </AsyncBoundary>
    </div>
  );
}
