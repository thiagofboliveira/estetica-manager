import { lazy } from "react";
import { createBrowserRouter, Navigate } from "react-router-dom";
import { NotFoundPage } from "@/ui/NotFoundPage";
import { AppLayout } from "@/app/layout/AppLayout";
import { GlobalErrorBoundary } from "@/app/layout/GlobalErrorBoundary";
import { RequireAuth } from "@/app/layout/RequireAuth";
import { LandingPage } from "@/features/landing/LandingPage";
import { LoginPage } from "@/features/onboarding/LoginPage";
import { SignupPage } from "@/features/onboarding/SignupPage";
import { AuthRecoveryListener } from "@/app/layout/AuthRecoveryListener";

import { AdminLayout } from "@/features/admin/AdminLayout";
import { SuperAdminLayout } from "@/features/admin/SuperAdminLayout";
import { FeatureGate } from "@/features/plan-features/FeatureGate";



// UX-03: páginas carregadas sob demanda (Suspense em GlobalErrorBoundary).
const HowWeCalculatePage = lazy(() => import("@/features/landing/HowWeCalculatePage").then((m) => ({ default: m.HowWeCalculatePage })));
const ResetPasswordPage = lazy(() => import("@/features/onboarding/ResetPasswordPage").then((m) => ({ default: m.ResetPasswordPage })));
const AssistantSettingsPage = lazy(() => import("@/features/assistant/AssistantSettingsPage").then((m) => ({ default: m.AssistantSettingsPage })));
const PatientsPage = lazy(() => import("@/features/patients/PatientsPage").then((m) => ({ default: m.PatientsPage })));
const NewPatientPage = lazy(() => import("@/features/patients/NewPatientPage").then((m) => ({ default: m.NewPatientPage })));
const DuplicatePatientsPage = lazy(() => import("@/features/patients/DuplicatePatientsPage").then((m) => ({ default: m.DuplicatePatientsPage })));
const PatientImportPage = lazy(() => import("@/features/patients/PatientImportPage").then((m) => ({ default: m.PatientImportPage })));
const PatientDetailPage = lazy(() => import("@/features/patients/PatientDetailPage").then((m) => ({ default: m.PatientDetailPage })));
const ProceduresPage = lazy(() => import("@/features/procedures/ProceduresPage").then((m) => ({ default: m.ProceduresPage })));
const NewProcedurePage = lazy(() => import("@/features/procedures/NewProcedurePage").then((m) => ({ default: m.NewProcedurePage })));
const ProcedureDetailPage = lazy(() => import("@/features/procedures/ProcedureDetailPage").then((m) => ({ default: m.ProcedureDetailPage })));
const NewSalePage = lazy(() => import("@/features/sales/NewSalePage").then((m) => ({ default: m.NewSalePage })));
const NewPackageSalePage = lazy(() => import("@/features/sales/NewPackageSalePage").then((m) => ({ default: m.NewPackageSalePage })));
const DashboardPage = lazy(() => import("@/features/dashboard/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const AgendaPage = lazy(() => import("@/features/agenda/AgendaPage").then((m) => ({ default: m.AgendaPage })));
const CashPage = lazy(() => import("@/features/cash/CashPage").then((m) => ({ default: m.CashPage })));
const SchedulePage = lazy(() => import("@/features/schedule/SchedulePage").then((m) => ({ default: m.SchedulePage })));
const ModoOcupadoPage = lazy(() => import("@/features/agenda/ModoOcupadoPage").then((m) => ({ default: m.ModoOcupadoPage })));
const FinancialSettingsPage = lazy(() => import("@/features/settings/FinancialSettingsPage").then((m) => ({ default: m.FinancialSettingsPage })));
const FixedExpensesPage = lazy(() => import("@/features/fixed-expenses/FixedExpensesPage").then((m) => ({ default: m.FixedExpensesPage })));
const PriceSimulatorPage = lazy(() => import("@/features/simulator/PriceSimulatorPage").then((m) => ({ default: m.PriceSimulatorPage })));
const ReportsPage = lazy(() => import("@/features/reports/ReportsPage").then((m) => ({ default: m.ReportsPage })));
const EstoquePage = lazy(() => import("@/features/vials/EstoquePage").then((m) => ({ default: m.EstoquePage })));
const RelationshipPage = lazy(() => import("@/features/relationship/RelationshipPage").then((m) => ({ default: m.RelationshipPage })));
const SetupWizardPage = lazy(() => import("@/features/admin/SetupWizardPage").then((m) => ({ default: m.SetupWizardPage })));
const AdminUsersPage = lazy(() => import("@/features/admin/AdminUsersPage").then((m) => ({ default: m.AdminUsersPage })));
const SuperAdminClinicsPage = lazy(() => import("@/features/admin/SuperAdminClinicsPage").then((m) => ({ default: m.SuperAdminClinicsPage })));
const SuperAdminMetricsPage = lazy(() => import("@/features/admin/SuperAdminMetricsPage").then((m) => ({ default: m.SuperAdminMetricsPage })));
const SuperAdminPlansPage = lazy(() => import("@/features/admin/SuperAdminPlansPage").then((m) => ({ default: m.SuperAdminPlansPage })));
const SuperAdminUsersPage = lazy(() => import("@/features/admin/SuperAdminUsersPage").then((m) => ({ default: m.SuperAdminUsersPage })));
const TermsOfServicePage = lazy(() => import("@/features/legal/TermsOfServicePage").then((m) => ({ default: m.TermsOfServicePage })));
const PrivacyPolicyPage = lazy(() => import("@/features/legal/PrivacyPolicyPage").then((m) => ({ default: m.PrivacyPolicyPage })));
const PublicBookingPage = lazy(() => import("@/features/public-booking/PublicBookingPage").then((m) => ({ default: m.PublicBookingPage })));
const BookingManagementPage = lazy(() => import("@/features/public-booking/BookingManagementPage").then((m) => ({ default: m.BookingManagementPage })));
const AnamnesisPage = lazy(() => import("@/features/anamnesis/AnamnesisPage").then((m) => ({ default: m.AnamnesisPage })));
const EvaluationFormPage = lazy(() => import("@/features/evaluations/EvaluationFormPage").then((m) => ({ default: m.EvaluationFormPage })));
const PublicAnamnesisPage = lazy(() => import("@/features/anamnesis/PublicAnamnesisPage").then((m) => ({ default: m.PublicAnamnesisPage })));
const PlansPage = lazy(() => import("@/features/billing/PlansPage").then((m) => ({ default: m.PlansPage })));
const PublicVipCardPage = lazy(() => import("@/features/loyalty/PublicVipCardPage").then((m) => ({ default: m.PublicVipCardPage })));
const ConfirmPresencePage = lazy(() => import("@/features/confirmation/ConfirmPresencePage").then((m) => ({ default: m.ConfirmPresencePage })));
const LoyaltyCatalogPage = lazy(() => import("@/features/loyalty/LoyaltyCatalogPage").then((m) => ({ default: m.LoyaltyCatalogPage })));

export const router = createBrowserRouter([

  {
    // G-08a: o boundary agora envolve a árvore INTEIRA, não só a
    // autenticada — /login e /setup são as telas do primeiro contato;
    // um erro de render nelas dava tela branca sem recuperação antes.
    element: <GlobalErrorBoundary />,
    children: [
      {
        element: <AuthRecoveryListener />,
        children: [
          { path: "/", element: <LandingPage /> },
          { path: "/como-calculamos", element: <HowWeCalculatePage /> },
          { path: "/termos", element: <TermsOfServicePage /> },
          { path: "/privacidade", element: <PrivacyPolicyPage /> },
          { path: "/planos", element: <PlansPage /> },
          { path: "/login", element: <LoginPage /> },
          { path: "/cadastro", element: <SignupPage /> },
          { path: "/redefinir-senha", element: <ResetPasswordPage /> },
          { path: "/reset-password", element: <Navigate to="/redefinir-senha" replace /> },
          { path: "/setup", element: <SetupWizardPage /> },
          { path: "/agendar/:slug", element: <PublicBookingPage /> },
          { path: "/agendamento/:id", element: <BookingManagementPage /> },
          { path: "/anamnese/:token", element: <PublicAnamnesisPage /> },
          { path: "/clube-vip/:code", element: <PublicVipCardPage /> },
          { path: "/confirmar/:token", element: <ConfirmPresencePage /> },
          {
            element: <RequireAuth />,

            children: [
          {
            path: "/super-admin",
            element: <SuperAdminLayout />,
            children: [
              { path: "clinicas", element: <SuperAdminClinicsPage /> },
              { path: "usuarios", element: <SuperAdminUsersPage /> },
              { path: "metricas", element: <SuperAdminMetricsPage /> },
              { path: "planos", element: <SuperAdminPlansPage /> },
              { index: true, element: <Navigate to="clinicas" replace /> },
            ]
          },
          {
            element: <AppLayout />,
            children: [
              { path: "/dashboard", element: <DashboardPage /> },
              // RR-01: "Quem chamar hoje?" e a Central de Disparos viraram uma tela só, em filas.
              { path: "/relacionamento", element: <RelationshipPage /> },
              { path: "/retornos", element: <Navigate to="/relacionamento?fila=retorno" replace /> },
              { path: "/disparos-whatsapp", element: <Navigate to="/relacionamento?fila=aniversarios" replace /> },
              { path: "/pacientes", element: <PatientsPage /> },
              { path: "/pacientes/novo", element: <NewPatientPage /> },
              { path: "/pacientes/importar", element: <PatientImportPage /> },
              { path: "/pacientes/duplicadas", element: <DuplicatePatientsPage /> },
              { path: "/pacientes/:id", element: <PatientDetailPage /> },
              { path: "/anamnese", element: <AnamnesisPage /> },
              { path: "/ficha-avaliacao", element: <EvaluationFormPage /> },
              { path: "/procedimentos", element: <ProceduresPage /> },
              { path: "/procedimentos/novo", element: <NewProcedurePage /> },
              { path: "/procedimentos/:id", element: <ProcedureDetailPage /> },
              { path: "/estoque", element: <FeatureGate feature="stock"><EstoquePage /></FeatureGate> },
              { path: "/vendas/nova", element: <NewSalePage /> },
              { path: "/vendas/nova-pacote", element: <NewPackageSalePage /> },
              { path: "/agenda", element: <AgendaPage /> },
              { path: "/agenda/rapido", element: <ModoOcupadoPage /> },
              { path: "/agenda/horarios", element: <SchedulePage /> },
              { path: "/assistente", element: <AssistantSettingsPage /> },
              { path: "/catalogo-vip", element: <FeatureGate feature="vip_club"><LoyaltyCatalogPage /></FeatureGate> },
              { path: "/fidelidade", element: <Navigate to="/catalogo-vip" replace /> },
              { path: "/caixa", element: <CashPage /> },
              { path: "/financeiro", element: <FinancialSettingsPage /> },
              { path: "/configuracoes-financeiras", element: <Navigate to="/financeiro" replace /> },

              { path: "/despesas-fixas", element: <FixedExpensesPage /> },

              { path: "/simulador", element: <PriceSimulatorPage /> },
              { path: "/relatorios", element: <ReportsPage /> },
              { path: "/assinatura", element: <PlansPage /> },
              { path: "*", element: <NotFoundPage /> },

            ],
          },
          {
            path: "/admin",
            element: <AdminLayout />,
            children: [
              { path: "usuarios", element: <AdminUsersPage /> },
              { index: true, element: <Navigate to="usuarios" replace /> },
            ],
          },
            ],
          },
        ],
      },
    ],
  },
]);

