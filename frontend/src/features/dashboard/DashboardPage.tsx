import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { formatBRL } from "@/lib/money/format";
import { add, cmp, money, ZERO } from "@/lib/money/money";
import { formatLocalDate } from "@/lib/format/date";
import { useAuth } from "@/lib/auth/AuthContext";
import { ClinicScopeSelector, type ClinicScopeValue } from "@/features/clinic-management/ClinicScopeSelector";
import { useDashboard } from "./hooks";
import type { Dashboard } from "./api";
import { useAgenda, useUnconfirmedSessions, useOpenPackages, usePendingBookings, useConfirmSession } from "@/features/agenda/hooks";
import { useRetentionCards } from "@/features/retention/hooks";
import { OnboardingChecklist } from "@/features/onboarding/OnboardingChecklist";
import { DashboardSkeleton } from "./DashboardSkeleton";
import { QuickRegisterCard } from "./QuickRegisterCard";
import { QuickLookupCard } from "./QuickLookupCard";
import { ROICard } from "./ROICard";
import { LossAlertsCard } from "./LossAlertsCard";
import { BotoxVialCard } from "@/features/vials/BotoxVialCard";
import { MonthlyAchievementsCard } from "./MonthlyAchievementsCard";
import { MESSAGES, fillTemplate, firstName } from "@/lib/constants/messages";
import { toWhatsAppUrl } from "@/lib/whatsapp";

import {
  IconCalendar,
  IconSparkles,
  IconWhatsApp,
  IconTarget,
  IconArrowRight,
  IconWallet,
  IconBarChart,
  IconCheck,
} from "@/ui/icons";
import styles from "./DashboardPage.module.css";

export function DashboardPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin" || user?.role === "superadmin" || Boolean(user?.is_superuser);
  const [clinicScope, setClinicScope] = useState<ClinicScopeValue>(() => ({
    scope: isAdmin && user?.clinic_id ? "clinic" : "me",
  }));

  const todayStr = useMemo(() => formatLocalDate(new Date()), []);
  const todayDateFormatted = useMemo(() => {
    return new Date().toLocaleDateString("pt-BR", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  }, []);

  const dashboardParams = useMemo(
    () => ({
      period: "this_month" as const,
      scope: clinicScope.scope,
      professional_id: clinicScope.professional_id,
    }),
    [clinicScope],
  );
  const dashboardQuery = useDashboard(dashboardParams);
  const todayAgendaQuery = useAgenda(todayStr, todayStr, {
    scope: clinicScope.scope,
    professional_id: clinicScope.professional_id,
  });
  const unconfirmedQuery = useUnconfirmedSessions();
  const retentionQuery = useRetentionCards();
  const openPackagesQuery = useOpenPackages();

  const todaySessions = todayAgendaQuery.data ?? [];
  const unconfirmedSessions = unconfirmedQuery.data ?? [];
  // Agendamentos novos da página pública, de qualquer data, que ela ainda não confirmou.
  // Ficam neste mesmo card (antes eram um aviso separado no topo, repetindo o assunto).
  const pendingBookingsQuery = usePendingBookings();
  const pendingBookings = pendingBookingsQuery.data ?? [];
  const confirmBooking = useConfirmSession();
  const pendingConfirmations = unconfirmedSessions.length + pendingBookings.length;
  const retentionCards = retentionQuery.data ?? [];
  const openPackages = openPackagesQuery.data ?? [];

  // Cálculos de oportunidades quentes
  const retentionStats = useMemo(() => {
    let totalPotential = ZERO;
    let dueCount = 0;
    for (const card of retentionCards) {
      totalPotential = add(totalPotential, money(card.total_potential_value || "0.00"));
      const timing = card.primary_opportunity?.timing;
      if (timing === "DUE" || timing === "OVERDUE") {
        dueCount++;
      }
    }
    return { totalPotential, dueCount, totalCards: retentionCards.length };
  }, [retentionCards]);

  // Lista prioritária de pacientes para chamar hoje (atrasados primeiro, depois janela ideal)
  const dueRetentionCards = useMemo(() => {
    return retentionCards
      .filter(
        (c) =>
          c.primary_opportunity?.timing === "DUE" ||
          c.primary_opportunity?.timing === "OVERDUE"
      )
      .sort((a, b) => {
        if (a.primary_opportunity?.timing === "OVERDUE" && b.primary_opportunity?.timing !== "OVERDUE") return -1;
        if (b.primary_opportunity?.timing === "OVERDUE" && a.primary_opportunity?.timing !== "OVERDUE") return 1;
        return cmp(money(b.total_potential_value || "0.00"), money(a.total_potential_value || "0.00"));
      });
  }, [retentionCards]);


  // Aguarda o dado principal antes de decidir entre onboarding e dashboard,
  // evitando o flash de onboarding quando dashboardQuery.data ainda é undefined.
  if (dashboardQuery.isLoading) {
    return <DashboardSkeleton />;
  }

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div className={styles.greetingGroup}>
          <h1 className={styles.greeting}>Painel de Controle</h1>
          <p className={styles.dateSubtitle}>{todayDateFormatted}</p>
        </div>
        <ClinicScopeSelector
          value={clinicScope}
          onChange={setClinicScope}
          professionalsCount={dashboardQuery.data?.professionals_count}
        />
      </header>


      <QuickRegisterCard />
      <QuickLookupCard />

      {/* Foco Operacional de Hoje */}
      <div className={styles.todayGrid}>
        {/* Card 1: Atendimentos de Hoje */}
        <div className={styles.todayCard}>
          <div className={styles.cardHeader}>
            <div className={styles.cardHeaderTitle}>
              <div className={styles.cardIcon}>
                <IconCalendar width="18" height="18" />
              </div>
              <h2 className={styles.cardTitle}>Atendimentos de Hoje</h2>
            </div>
            <span className={styles.countBadge}>
              {todaySessions.length} {todaySessions.length === 1 ? "cliente" : "clientes"}
            </span>
          </div>

          {todaySessions.length === 0 ? (
            <div className={styles.cardEmpty}>
              <p>Nenhum atendimento marcado para hoje.</p>
              <p style={{ fontSize: "12.5px" }}>
                Aproveite para divulgar horários livres pelo WhatsApp ou chamar clientes com retorno previsto!
              </p>
            </div>
          ) : (
            <div className={styles.appointmentList}>
              {todaySessions.slice(0, 3).map((session) => (
                <div key={session.id} className={styles.appointmentItem}>
                  <div className={styles.appointmentInfo}>
                    <span className={styles.appointmentPatient}>{session.patient_name}</span>
                    <span className={styles.appointmentProcedure}>
                      {session.procedure_name}
                      {session.professional_name ? ` • ${session.professional_name}` : ""}
                    </span>
                  </div>
                  <span className={styles.appointmentTime}>
                    {new Date(session.scheduled_at).toLocaleTimeString("pt-BR", {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </span>
                </div>
              ))}
              {todaySessions.length > 3 && (
                <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                  + {todaySessions.length - 3} outros atendimentos hoje
                </span>
              )}
            </div>
          )}

          <Link to="/agenda" className={styles.cardLink}>
            <span>Ver agenda completa</span>
            <IconArrowRight width="14" height="14" />
          </Link>
        </div>

        {/* Card 2: Confirmações de Presença (Anti-No-Show) */}
        <div className={styles.todayCard}>
          <div className={styles.cardHeader}>
            <div className={styles.cardHeaderTitle}>
              <div
                className={styles.cardIcon}
                style={{
                  background: pendingConfirmations > 0 ? "rgba(183, 121, 31, 0.12)" : undefined,
                  color: pendingConfirmations > 0 ? "#b7791f" : undefined,
                }}
              >
                {pendingConfirmations > 0 ? (
                  <IconWhatsApp width="18" height="18" />
                ) : (
                  <IconCheck width="18" height="18" />
                )}
              </div>
              <h2 className={styles.cardTitle}>Confirmações de Presença</h2>
            </div>
            {pendingConfirmations > 0 && (
              <span
                className={styles.countBadge}
                style={{ background: "rgba(183, 121, 31, 0.15)", color: "#8a5a14" }}
              >
                {pendingConfirmations} pendente{pendingConfirmations === 1 ? "" : "s"}
              </span>
            )}
          </div>

          {pendingBookings.length > 0 && (
            <div className={styles.appointmentList}>
              <p style={{ fontSize: "13px", color: "var(--text)", margin: 0 }}>
                <strong>{pendingBookings.length}</strong> agendamento{pendingBookings.length === 1 ? "" : "s"} novo
                {pendingBookings.length === 1 ? "" : "s"} pela sua página, esperando você confirmar:
              </p>
              {pendingBookings.slice(0, 3).map((b) => (
                <div key={b.id} className={styles.appointmentItem}>
                  <div className={styles.appointmentInfo}>
                    <span className={styles.appointmentPatient}>{b.patient_name ?? b.patient_name_hint ?? "Contato novo"}</span>
                    <span className={styles.appointmentProcedure}>
                      {b.procedure_name ?? "Procedimento"} •{" "}
                      {new Date(b.scheduled_at).toLocaleString("pt-BR", {
                        weekday: "short",
                        day: "2-digit",
                        month: "2-digit",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </span>
                  </div>
                  <button
                    type="button"
                    className="button button--ghost tap-target"
                    disabled={confirmBooking.isPending}
                    onClick={() => confirmBooking.mutate({ session_id: b.id, type: "BOOKING" })}
                  >
                    Confirmar
                  </button>
                </div>
              ))}
              {pendingBookings.length > 3 && (
                <Link to="/agenda?visao=lista" style={{ fontSize: "12.5px" }}>
                  Ver mais {pendingBookings.length - 3} na agenda
                </Link>
              )}
            </div>
          )}

          {unconfirmedSessions.length === 0 ? (
            pendingBookings.length > 0 ? null : (
            <div className={styles.cardEmpty}>
              <p>Tudo em dia! 🎉</p>
              <p style={{ fontSize: "12.5px" }}>
                Não há confirmações pendentes para amanhã. Suas clientes agendadas já estão confirmadas.
              </p>
            </div>
            )
          ) : (
            <div className={styles.appointmentList}>
              <p style={{ fontSize: "13px", color: "var(--text)", margin: 0 }}>
                Você tem <strong>{unconfirmedSessions.length}</strong> atendimento
                {unconfirmedSessions.length === 1 ? "" : "s"} agendado
                {unconfirmedSessions.length === 1 ? "" : "s"} para amanhã aguardando confirmação no WhatsApp para evitar faltas.
              </p>
              {unconfirmedSessions.slice(0, 3).map((item) => (
                <div key={item.session_id} className={styles.appointmentItem}>
                  <div className={styles.appointmentInfo}>
                    <span className={styles.appointmentPatient}>{item.patient_name}</span>
                    <span className={styles.appointmentProcedure}>{item.procedure_name}</span>
                  </div>
                  <a
                    href={item.whatsapp_link}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: "4px",
                      color: "#4a6b57",
                      fontWeight: 600,
                      fontSize: "12.5px",
                    }}
                  >
                    Confirmar
                  </a>
                </div>
              ))}
            </div>
          )}

          <Link to="/agenda" className={styles.cardLink}>
            <span>Gerenciar na agenda</span>
            <IconArrowRight width="14" height="14" />
          </Link>
        </div>

        {/* Card 3: Quem Chamar Hoje (Retornos e Reengajamento) */}
        <div className={styles.todayCard}>
          <div className={styles.cardHeader}>
            <div className={styles.cardHeaderTitle}>
              <div
                className={styles.cardIcon}
                style={{
                  background: dueRetentionCards.length > 0 ? "rgba(225, 29, 72, 0.12)" : undefined,
                  color: dueRetentionCards.length > 0 ? "#a3213f" : undefined,
                }}
              >
                <IconTarget width="18" height="18" />
              </div>
              <h2 className={styles.cardTitle}>Quem Chamar Hoje</h2>
            </div>
            <span
              className={styles.countBadge}
              style={{
                background:
                  dueRetentionCards.length > 0
                    ? "rgba(225, 29, 72, 0.15)"
                    : "rgba(34, 197, 94, 0.15)",
                color: dueRetentionCards.length > 0 ? "#a3213f" : "#4a6b57",
              }}
            >
              {dueRetentionCards.length > 0
                ? `${dueRetentionCards.length} para chamar`
                : "Tudo em dia"}
            </span>
          </div>

          {dueRetentionCards.length === 0 ? (
            <div className={styles.cardEmpty}>
              <p>Tudo em dia! 🎉</p>
              <p style={{ fontSize: "12.5px" }}>
                Nenhum paciente com retorno vencendo hoje. Suas clientes estão com retornos agendados ou no prazo ideal.
              </p>
            </div>
          ) : (
            <div className={styles.appointmentList}>
              {dueRetentionCards.slice(0, 3).map((card) => {
                const isOverdue = card.primary_opportunity?.timing === "OVERDUE";
                const daysDiff = card.primary_opportunity?.days_diff ?? 0;
                const defaultMsg = fillTemplate(MESSAGES.RETENTION.WHATSAPP_DEFAULT, {
                  patient_name: firstName(card.patient_name),
                  procedure_name: card.primary_opportunity?.procedure_name || "procedimento",
                });
                const whatsappUrl = card.whatsapp_enabled
                  ? toWhatsAppUrl(card.patient_phone, defaultMsg)
                  : null;

                return (
                  <div key={card.patient_id} className={styles.appointmentItem}>
                    <div className={styles.appointmentInfo}>
                      <span className={styles.appointmentPatient}>{card.patient_name}</span>
                      <span className={styles.appointmentProcedure}>
                        {card.primary_opportunity?.procedure_name} •{" "}
                        <span
                          style={{
                            fontWeight: 600,
                            color: isOverdue ? "#b4473c" : "#3b5846",
                          }}
                        >
                          {isOverdue ? `${Math.abs(daysDiff)}d atrasado` : "Na janela"}
                        </span>
                      </span>
                    </div>
                    {whatsappUrl ? (
                      <a
                        href={whatsappUrl}
                        target="_blank"
                        rel="noreferrer"
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "4px",
                          color: "#4a6b57",
                          fontWeight: 600,
                          fontSize: "12.5px",
                          textDecoration: "none",
                          flexShrink: 0,
                        }}
                        title={`Enviar WhatsApp para ${card.patient_name}`}
                      >
                        <IconWhatsApp width="14" height="14" />
                        <span>Chamar</span>
                      </a>
                    ) : (
                      <Link
                        to="/relacionamento?fila=retorno"
                        style={{
                          color: "var(--accent)",
                          fontWeight: 600,
                          fontSize: "12.5px",
                          textDecoration: "none",
                          flexShrink: 0,
                        }}
                      >
                        Ver
                      </Link>
                    )}
                  </div>
                );
              })}
              {dueRetentionCards.length > 3 && (
                <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                  + {dueRetentionCards.length - 3} outros retornos hoje
                </span>
              )}
            </div>
          )}

          <Link to="/relacionamento?fila=retorno" className={styles.cardLink}>
            <span>Ver todos os retornos</span>
            <IconArrowRight width="14" height="14" />
          </Link>
        </div>
      </div>

      {/* UX: o número que a profissional veio ver (lucro do mês) vem primeiro. */}
      {/* Resumo Financeiro do Mês (Visão Executiva) */}
      <AsyncBoundary
        query={dashboardQuery}
        skeleton={<p>Carregando resumo do mês…</p>}
        empty={
          <EmptyState
            tone="first-run"
            title="Nenhuma venda registrada ainda"
            body="Registre sua primeira venda para ver o faturamento e lucro do mês."
          />
        }
        isEmpty={(d) => !d.has_any_data}
      >
        {(dashboard) => (
          <section className={styles.section} aria-label="Resumo Financeiro do Mês">
            <div className={styles.sectionHeader}>
              <h2 className={styles.sectionTitle}>Resumo Financeiro deste Mês</h2>
              <Link to="/relatorios" className={styles.sectionLink}>
                <span>Ver relatórios detalhados</span>
                <IconArrowRight width="14" height="14" />
              </Link>
            </div>

            {/* Card de Conquistas Mensais ("Seu Mês no Bolso") */}
            <MonthlyAchievementsCard
              scope={clinicScope.scope}
              professionalId={clinicScope.professional_id}
            />

            {renderMonthlyKpis(dashboard)}

            {/* ROI do Motor de Retenção */}
            <ROICard params={dashboardParams} />

            {/* AI-04: só do próprio profissional (a regra do backend é por conta) */}
            {clinicScope.scope === "me" && <LossAlertsCard />}
          </section>
        )}
      </AsyncBoundary>

      {/* Checklist de primeiro acesso (não bloqueante) */}
      <OnboardingChecklist hasAnySale={Boolean(dashboardQuery.data?.has_any_data)} />



      {/* Alerta Inteligente de Insumos Críticos & Frascos de Botox Abertos */}
      <BotoxVialCard />

      {/* Oportunidades & Pacotes em Aberto */}
      <div className={styles.opportunitiesGrid}>
        {/* Card de Oportunidades de Retorno */}
        <div className={styles.opportunityCard}>
          <div className={styles.opportunityContent}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", color: "var(--accent)" }}>
              <IconTarget width="18" height="18" />
              <h3 className={styles.opportunityTitle}>Oportunidades de Retorno</h3>
            </div>
            <p className={styles.opportunityDesc}>
              Clientes na janela ideal para retoque ou novas sessões esta semana.
            </p>
            <div className={styles.opportunityHighlight}>
              {formatBRL(retentionStats.totalPotential)}
            </div>
            <span style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>
              {retentionStats.dueCount} {retentionStats.dueCount === 1 ? "cliente pronta" : "clientes prontas"} para contato hoje
            </span>
          </div>
          <Link to="/relacionamento?fila=retorno" className={styles.cardLink}>
            <span>Chamar clientes no WhatsApp</span>
            <IconArrowRight width="14" height="14" />
          </Link>
        </div>

        {/* Card de Pacotes em Aberto */}
        <div className={styles.opportunityCard}>
          <div className={styles.opportunityContent}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", color: "var(--accent)" }}>
              <IconSparkles width="18" height="18" />
              <h3 className={styles.opportunityTitle}>Pacotes com Sessões em Aberto</h3>
            </div>
            <p className={styles.opportunityDesc}>
              Pacotes já comercializados que possuem créditos de sessões aguardando agendamento.
            </p>
            <div className={styles.opportunityHighlight}>
              {openPackages.length} {openPackages.length === 1 ? "pacote ativo" : "pacotes ativos"}
            </div>
            <span style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>
              Incentive suas clientes a agendarem para manter a frequência
            </span>
          </div>
          <Link to="/agenda" className={styles.cardLink}>
            <span>Agendar sessões pendentes</span>
            <IconArrowRight width="14" height="14" />
          </Link>
        </div>
      </div>

      {/* Atalhos Rápidos para a Central de Relatórios */}
      <section className={styles.section} aria-label="Acesso Rápido a Relatórios">
        <div className={styles.sectionHeader}>
          <h2 className={styles.sectionTitle}>Central de Relatórios</h2>
          <Link to="/relatorios" className={styles.sectionLink}>
            <span>Abrir todos</span>
            <IconArrowRight width="14" height="14" />
          </Link>
        </div>

        <div className={styles.reportsHub}>
          <Link to="/relatorios" className={styles.reportShortcut}>
            <div className={styles.reportShortcutIcon}>
              <IconWallet width="16" height="16" />
            </div>
            <div className={styles.reportShortcutText}>
              <span className={styles.reportShortcutTitle}>Financeiro</span>
              <span className={styles.reportShortcutDesc}>Despesas e ticket médio</span>
            </div>
          </Link>

          <Link to="/relatorios" className={styles.reportShortcut}>
            <div className={styles.reportShortcutIcon}>
              <IconCalendar width="16" height="16" />
            </div>
            <div className={styles.reportShortcutText}>
              <span className={styles.reportShortcutTitle}>Agendamentos</span>
              <span className={styles.reportShortcutDesc}>Presença e no-show</span>
            </div>
          </Link>

          <Link to="/relatorios" className={styles.reportShortcut}>
            <div className={styles.reportShortcutIcon}>
              <IconTarget width="16" height="16" />
            </div>
            <div className={styles.reportShortcutText}>
              <span className={styles.reportShortcutTitle}>Fidelização</span>
              <span className={styles.reportShortcutDesc}>Retornos e reativação</span>
            </div>
          </Link>

          <Link to="/relatorios" className={styles.reportShortcut}>
            <div className={styles.reportShortcutIcon}>
              <IconBarChart width="16" height="16" />
            </div>
            <div className={styles.reportShortcutText}>
              <span className={styles.reportShortcutTitle}>Procedimentos</span>
              <span className={styles.reportShortcutDesc}>Ranking de lucratividade</span>
            </div>
          </Link>
        </div>
      </section>
    </div>
  );
}

function renderMonthlyKpis(dashboard: Dashboard) {
  const { fixed_expenses_total, net_profit_after_fixed_expenses } = dashboard;
  const breakevenCovered =
    dashboard.breakeven_remaining_amount != null
      ? !(Number(dashboard.breakeven_remaining_amount) > 0)
      : null;

  return (
    <div className={styles.metricGrid}>
      <div className={styles.kpiCard}>
        <span className={styles.kpiLabel}>Faturamento do Mês</span>
        <strong className={styles.kpiValue}>
          {formatBRL(money(dashboard.gross_revenue))}
        </strong>
        <span className={styles.kpiNote}>
          {dashboard.sale_count} {dashboard.sale_count === 1 ? "venda" : "vendas"} realizadas
        </span>
      </div>

      <div className={styles.kpiCard}>
        <span className={styles.kpiLabel}>Lucro Real do Mês</span>
        <strong className={styles.kpiValue} style={{ color: "var(--accent)" }}>
          {net_profit_after_fixed_expenses != null
            ? formatBRL(money(net_profit_after_fixed_expenses))
            : formatBRL(money(dashboard.net_profit))}
        </strong>
        <span className={styles.kpiNote}>
          {fixed_expenses_total != null
            ? `Após deduzir ${formatBRL(money(fixed_expenses_total))} em despesas fixas`
            : "Após custos de insumos e taxas"}
        </span>
      </div>

      {dashboard.breakeven_remaining_amount != null && (
        <div
          className={`${styles.kpiCard} ${
            breakevenCovered ? styles.kpiCardSuccess : styles.kpiCardAlert
          }`}
        >
          <span className={styles.kpiLabel}>Ponto de Equilíbrio</span>
          <strong className={styles.kpiValue} style={{ fontSize: "16px" }}>
            {breakevenCovered ? (
              "Custos cobertos! 🎉"
            ) : (
              <>Faltam {formatBRL(money(dashboard.breakeven_remaining_amount))}</>
            )}
          </strong>
          <span className={styles.kpiNote}>
            {breakevenCovered
              ? "Você já cobriu suas despesas fixas este mês"
              : dashboard.breakeven_remaining_sessions_estimate != null
                ? `Estimativa de ~${dashboard.breakeven_remaining_sessions_estimate} atendimentos para equilíbrio`
                : "Necessário para pagar despesas fixas"}
          </span>
        </div>
      )}

      <div className={styles.kpiCard}>
        <span className={styles.kpiLabel}>A Receber</span>
        <strong className={styles.kpiValue}>
          {formatBRL(money(dashboard.receivable_amount))}
        </strong>
        <span className={styles.kpiNote}>Saldos pendentes ou parcelamentos</span>
      </div>
    </div>
  );
}
