import { useMemo, useState } from "react";
import { useAgenda } from "@/features/agenda/hooks";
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
import { ProfitStrip } from "./ProfitStrip";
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
  const sessions = agendaQuery.data ?? [];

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

      {/* Três perguntas, nesta ordem: quem atendo hoje, o que preciso fazer, quanto ganhei.
          O resto do mês (meta, campeão, retorno, alertas de margem) mora em Relatórios. */}
      <NextAppointmentCard sessions={sessions} />

      <div className={styles.columns}>
        <TodaySection
          sessions={sessions}
          isLoading={agendaQuery.isLoading}
          isError={agendaQuery.isError}
          whose={whose}
        />
        {/* Pendências são sempre da própria conta: é ela quem aceita, confirma e conclui. */}
        <TodoQueue hideValues={hideValues} onlyMine={clinicAdmin && whose !== "só você"} />
      </div>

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

      {!firstAccess && <OnboardingChecklist hasAnySale={Boolean(dashboardQuery.data?.has_any_data)} />}
    </div>
  );
}
