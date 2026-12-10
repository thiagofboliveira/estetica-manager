import { useEffect, useState } from "react";
import { Link, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "@/lib/auth/AuthContext";
import { getImpersonationState, stopImpersonation } from "@/lib/auth/impersonation";
import { ImpersonationBanner } from "./ImpersonationBanner";
import { TrialCountdownBanner } from "@/features/billing/TrialCountdownBanner";
import { Sidebar } from "./Sidebar";
import {
  IconSparkles,
  IconPlus,
  IconShield,
  IconCrown,
  IconLogout,
  IconWhatsApp,
  IconMenu,
  IconX,
} from "@/ui/icons";
import { ThemeToggle } from "@/ui/ThemeToggle";
import { PushToggle } from "@/features/agenda/PushToggle";
import { useNewBookingAlerts } from "@/features/agenda/useNewBookingAlerts";
import { PWAInstallBanner } from "@/ui/PWAInstallBanner";
import styles from "./AppLayout.module.css";

export function AppLayout() {
  const { user, logout, checkAuth } = useAuth();
  const navigate = useNavigate();
  const isAdmin = user?.role === "admin";
  const isGlobalAdmin = user?.role === "superadmin";
  const [drawerOpen, setDrawerOpen] = useState(false);
  useNewBookingAlerts();

  // Com o drawer aberto a página de trás não rola: no Android, rolar a página
  // esconde a barra de endereço e muda a altura da tela por baixo do menu.
  useEffect(() => {
    if (!drawerOpen) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawerOpen(false);
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      window.removeEventListener("keydown", onKey);
    };
  }, [drawerOpen]);

  // Sem isso, sair pelo link do header (em vez do botão do banner) deixava
  // o estado de impersonação pendurado em sessionStorage indefinidamente —
  // sobretudo no caso self-impersonation, onde o banner nem aparece.
  async function handleExitToSuperAdmin(e: React.MouseEvent) {
    if (getImpersonationState().isImpersonating) {
      e.preventDefault();
      stopImpersonation();
      await checkAuth();
      navigate("/super-admin", { replace: true });
    }
  }

  return (
    <div className={styles.appLayout}>
      <ImpersonationBanner />

      {/* Sidebar — fixa no desktop, drawer retrátil no mobile (F6-04) */}
      <aside className={`${styles.sidebarRail} ${drawerOpen ? styles.sidebarRailOpen : ""}`}>
        <div className={styles.sidebarHeader}>
          <Link to="/dashboard" className={styles.brandLogo} onClick={() => setDrawerOpen(false)}>
            <div className={styles.logoBadge}>
              <IconSparkles width="18" height="18" />
            </div>
            <div className={styles.brandText}>
              <span className={styles.brandName}>Lumina</span>
              <span className={styles.brandSub}>Estética Manager</span>
            </div>
          </Link>
          <button
            type="button"
            className={styles.drawerCloseBtn}
            onClick={() => setDrawerOpen(false)}
            aria-label="Fechar menu"
          >
            <IconX width="20" height="20" />
          </button>
        </div>

        <Sidebar onNavigate={() => setDrawerOpen(false)} />

        <div className={styles.sidebarFooter}>
          <div className={styles.userAvatar}>{user?.name?.[0]?.toUpperCase() ?? "U"}</div>
          <div className={styles.sidebarFooterInfo}>
            <span className={styles.sidebarFooterName}>{user?.name ?? "Usuária"}</span>
            <span className={styles.sidebarFooterClinic}>{user?.clinic_name || "Clínica Principal"}</span>
            <Link
              to="/assinatura"
              className={styles.sidebarFooterPlan}
              onClick={() => setDrawerOpen(false)}
            >
              Planos & Assinatura
            </Link>
          </div>
          <button
            type="button"
            onClick={logout}
            className={styles.btnLogout}
            title="Encerrar sessão"
          >
            <IconLogout width="16" height="16" />
          </button>
        </div>
      </aside>

      {drawerOpen && (
        <div
          className={styles.drawerOverlay}
          onClick={() => setDrawerOpen(false)}
          aria-hidden
        />
      )}

      <div className={styles.contentColumn}>
        <TrialCountdownBanner />
        {/* Top bar fina — ações rápidas, tema, atalhos admin (F6-02) */}
        <header className={styles.topHeader}>
          <button
            type="button"
            className={styles.hamburgerBtn}
            onClick={() => setDrawerOpen(true)}
            aria-label="Abrir menu"
          >
            <IconMenu width="22" height="22" />
          </button>

          <div className={styles.headerRight}>
            <Link
              to="/agenda/rapido"
              className={styles.btnNovaVenda}
              title="Ver horários livres e responder rápido no WhatsApp"
            >
              <IconWhatsApp width="16" height="16" />
              <span>Modo Ocupado</span>
            </Link>

            <PushToggle />

            <Link to="/vendas/nova" className={styles.btnNovaVenda} aria-label="Nova venda">
              <IconPlus width="16" height="16" />
              <span>Nova Venda</span>
            </Link>

            <ThemeToggle />

            {isAdmin && (
              <Link to="/admin" className={styles.adminLink} title="Painel da Clínica">
                <IconShield width="15" height="15" />
                <span>Admin</span>
              </Link>
            )}
            {isGlobalAdmin && (
              <Link
                to="/super-admin"
                className={styles.superAdminLink}
                title="Painel Plataforma SaaS"
                onClick={handleExitToSuperAdmin}
              >
                <IconCrown width="15" height="15" />
                <span>Painel SaaS</span>
              </Link>
            )}
          </div>
        </header>

        {/* Page Content */}
        <main className={styles.mainContent}>
          <div className={styles.contentContainer}>
            <Outlet />
          </div>
        </main>
        <PWAInstallBanner />
      </div>
    </div>
  );
}
