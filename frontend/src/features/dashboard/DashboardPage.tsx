import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAgenda, useOpenPackages } from "@/features/agenda/hooks";
import { ClinicScopeSelector } from "@/features/clinic-management/ClinicScopeSelector";
import {
  isClinicAdmin,
  scopeLabel,
  useClinicScope,
  useClinicUsers,
} from "@/features/clinic-management/useClinicScope";
import { OnboardingChecklist } from "@/features/onboarding/OnboardingChecklist";
import { useAuth } from "@/lib/auth/AuthContext";
import { formatLocalDate } from "@/lib/format/date";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { DashboardSkeleton } from "./DashboardSkeleton";
import { useDashboard } from "./hooks";
import { LossAlertsCard } from "./LossAlertsCard";
import { MonthlyAchievementsCard } from "./MonthlyAchievementsCard";
import { ProfitStrip } from "./ProfitStrip";
import { ROICard } from "./ROICard";
import { NextAppointmentCard, TodaySection } from "./TodaySection";
import { TodoQueue } from "./TodoQueue";
import styles from "./Home.module.css";

const HIDE_KEY = "estetica_hide_values";

export function DashboardPage() {
  const { user } = useAuth();
  // Mesmo filtro da Agenda: as duas telas mostram sempre os mesmos atendimentos.
  const [clinicScope, setClinicScope] = useClinicScope();
  const clinicUsers = useClinicUsers();
  const clinicAdmin = isClinicAdmin(user);
  const whose = clinicAdmin ? scopeLabel(clinicScope, clinicUsers.data ?? [], user?.id) : null;
  const [hideValues, setHideValues] = useState(() => localStorage.getItem(HIDE_KEY) === "true");
  // No celular "Seu mês" começa fechado; no desktop sobra espaço.
  const [monthOpen, setMonthOpen] = useState(
    () => window.matchMedia?.("(min-width: 901px)").matches ?? true,
  );

  const today = useMemo(() => formatLocalDate(new Date()), []);
  const todayLabel = useMemo(
    () => new Date().toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" }),
    [],
  );

  const dashboardParams = useMemo(
    () => ({
      period: "this_month" as const,
      scope: clinicScope.scope,
      professional_id: clinicScope.professional_id,
    }),
    [clinicScope],
  );
  const dashboardQuery = useDashboard(dashboardParams);
  const agendaQuery = useAgenda(today, today, {
    scope: clinicScope.scope,
    professional_id: clinicScope.professional_id,
  });
  const openPackagesQuery = useOpenPackages();
  const sessions = agendaQuery.data ?? [];
  const openPackages = openPackagesQuery.data ?? [];

  // Espera o dado principal antes de decidir entre primeiro acesso e painel.
  if (dashboardQuery.isLoading) {
    return <DashboardSkeleton />;
  }

  const firstAccess = dashboardQuery.data?.has_any_data === false;

  function toggleValues() {
    setHideValues((v) => {
      localStorage.setItem(HIDE_KEY, String(!v));
      return !v;
    });
  }

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <h1 className={styles.heading}>{firstAccess ? "Bem-vinda!" : "Início"}</h1>
          <p className={styles.date}>{todayLabel}</p>
        </div>
        <ClinicScopeSelector
          value={clinicScope}
          onChange={setClinicScope}
          professionalsCount={dashboardQuery.data?.professionals_count}
        />
      </header>

      {firstAccess && <OnboardingChecklist hasAnySale={false} />}

      <NextAppointmentCard sessions={sessions} />

      <AsyncBoundary query={dashboardQuery} skeleton={<p>Carregando resumo do mês…</p>} empty={null}>
        {(dashboard) =>
          dashboard.has_any_data ? (
            <ProfitStrip dashboard={dashboard} hidden={hideValues} onToggle={toggleValues} />
          ) : (
            <section className={styles.profitEmpty} aria-label="Lucro do mês">
              <strong>Seu lucro real aparece depois da 1ª venda</strong>
              <span className={styles.muted}>
                Faturamento menos insumos, taxas e despesas: o que sobra de verdade.
              </span>
            </section>
          )
        }
      </AsyncBoundary>

      <div className={styles.columns}>
        {/* Pendências são sempre da própria conta: é ela quem aceita, confirma e conclui. */}
        <TodoQueue hideValues={hideValues} onlyMine={clinicAdmin && whose !== "só você"} />
        <TodaySection
          sessions={sessions}
          isLoading={agendaQuery.isLoading}
          isError={agendaQuery.isError}
          whose={whose}
        />
      </div>

      {dashboardQuery.data?.has_any_data && (
        <details
          className={styles.month}
          open={monthOpen}
          onToggle={(e) => setMonthOpen(e.currentTarget.open)}
        >
          <summary className={styles.title}>Seu mês</summary>
          {openPackages.length > 0 && (
            <Link to="/agenda" className={styles.packages}>
              <span>
                Pacotes com sessões em aberto: <b>{openPackages.length}</b>
              </span>
              <span>Agendar →</span>
            </Link>
          )}
          {hideValues ? (
            <p className={styles.muted}>Valores ocultos. Toque no olho para ver o resumo do mês.</p>
          ) : (
            monthOpen && (
              <>
                <MonthlyAchievementsCard
                  scope={clinicScope.scope}
                  professionalId={clinicScope.professional_id}
                />
                <ROICard params={dashboardParams} />
                {/* AI-04: só do próprio profissional (a regra do backend é por conta) */}
                {clinicScope.scope === "me" && <LossAlertsCard />}
              </>
            )
          )}
        </details>
      )}

      {!firstAccess && <OnboardingChecklist hasAnySale={Boolean(dashboardQuery.data?.has_any_data)} />}
    </div>
  );
}
