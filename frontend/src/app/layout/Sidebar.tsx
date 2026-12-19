import { useState, type ComponentType, type SVGProps } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  IconDashboard,
  IconInfo,
  IconBarChart,
  IconTarget,
  IconCalendar,
  IconUsers,
  IconGift,
  IconSparkles,
  IconWallet,
  IconReceipt,
  IconTrendingUp,
  IconClipboard,
  IconDroplet,
  IconCreditCard,
  IconTag,
  IconEdit,
  IconChevronDown, IconChat } from "@/ui/icons";
import type { FeatureKey } from "@/features/plan-features/planFeaturesApi";
import { usePlanFeatures } from "@/features/plan-features/usePlanFeatures";
import { requestTour } from "@/features/onboarding/tour";
import styles from "./Sidebar.module.css";

type Icon = ComponentType<SVGProps<SVGSVGElement>>;
/** `tour`: destino do tutorial do primeiro acesso (features/onboarding/tour.ts). */
type NavItem = { to: string; label: string; Icon: Icon; end?: boolean; feature?: FeatureKey; tour?: string };
type NavGroup = { id: string; label: string; Icon: Icon; items: NavItem[] };

// Uso diário fica solto (cada grupo é um toque a mais com o celular numa mão).
const PRIMARY: NavItem[] = [
  { to: "/dashboard", label: "Início", Icon: IconDashboard, end: true, tour: "inicio" },
  { to: "/agenda", label: "Agenda", Icon: IconCalendar, tour: "agenda" },
  { to: "/relacionamento", label: "Relacionamento", Icon: IconTarget, tour: "relacionamento" },
  { to: "/pacientes", label: "Pacientes", Icon: IconUsers },
];

const NAV_GROUPS: NavGroup[] = [
  {
    id: "finance",
    label: "Gestão financeira",
    Icon: IconWallet,
    items: [
      { to: "/caixa", label: "Caixa do dia", Icon: IconWallet },
      { to: "/financeiro", label: "Financeiro", Icon: IconCreditCard },
      { to: "/despesas-fixas", label: "Despesas fixas", Icon: IconReceipt },
      { to: "/relatorios", label: "Relatórios", Icon: IconBarChart },
      { to: "/simulador", label: "Simulador de preço", Icon: IconTrendingUp },
    ],
  },
  {
    id: "marketing",
    label: "Marketing e fidelidade",
    Icon: IconTag,
    items: [
      { to: "/assistente", label: "Assistente do link", Icon: IconChat },
      { to: "/catalogo-vip", label: "Clube VIP", Icon: IconGift, feature: "vip_club" },
    ],
  },
  {
    id: "records",
    label: "Cadastros",
    Icon: IconClipboard,
    items: [
      { to: "/procedimentos", label: "Procedimentos", Icon: IconSparkles },
      { to: "/estoque", label: "Estoque e insumos", Icon: IconDroplet, feature: "stock" },
      { to: "/anamnese", label: "Anamnese", Icon: IconEdit },
      { to: "/ficha-avaliacao", label: "Ficha de avaliação", Icon: IconClipboard },
    ],
  },
];

const STORAGE_KEY = "lumina.nav.openGroups";

function isUnder(pathname: string, to: string) {
  return pathname === to || pathname.startsWith(to + "/");
}

function groupOf(pathname: string) {
  return NAV_GROUPS.find((g) => g.items.some((i) => isUnder(pathname, i.to)))?.id;
}

function loadOpen(): string[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

type Props = {
  onNavigate?: () => void;
};

/**
 * Menu em dois níveis (PV-05): quatro itens de uso diário soltos e o resto
 * em grupos recolhíveis. O grupo da página atual abre sozinho; os grupos que
 * ela abriu ficam lembrados no aparelho. onNavigate fecha o drawer mobile.
 */
export function Sidebar({ onNavigate }: Props) {
  const { pathname } = useLocation();
  const { isEnabled } = usePlanFeatures();
  // Some o que o plano da clínica não libera; grupo vazio some junto.
  const groups = NAV_GROUPS.map((g) => ({
    ...g,
    items: g.items.filter((i) => !i.feature || isEnabled(i.feature)),
  })).filter((g) => g.items.length > 0);
  const [open, setOpen] = useState<string[]>(() => {
    const saved = loadOpen();
    const active = groupOf(pathname);
    return active && !saved.includes(active) ? [...saved, active] : saved;
  });

  // Ao navegar para uma página de grupo fechado (por um link no meio da
  // tela, por exemplo), o grupo abre — ajuste de estado durante o render,
  // sem efeito.
  const [lastPath, setLastPath] = useState(pathname);
  if (lastPath !== pathname) {
    setLastPath(pathname);
    const active = groupOf(pathname);
    if (active && !open.includes(active)) setOpen([...open, active]);
  }

  function toggle(id: string) {
    const next = open.includes(id) ? open.filter((g) => g !== id) : [...open, id];
    setOpen(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // modo privado: só não lembra
    }
  }

  const link = (item: NavItem, nested = false) => (
    <li key={item.to}>
      <NavLink
        to={item.to}
        end={item.end}
        onClick={onNavigate}
        data-tour={item.tour}
        className={({ isActive }) =>
          [styles.navItem, nested && styles.navItemNested, isActive && styles.navItemActive]
            .filter(Boolean)
            .join(" ")
        }
      >
        <span className={styles.navIcon}>
          <item.Icon width={nested ? "16" : "18"} height={nested ? "16" : "18"} />
        </span>
        <span>{item.label}</span>
      </NavLink>
    </li>
  );

  return (
    <nav className={styles.sidebar} aria-label="Navegação principal">
      <ul className={styles.navList}>{PRIMARY.map((item) => link(item))}</ul>

      <div className={styles.divider} role="presentation" />

      <ul className={styles.navList}>
        {groups.map((group) => {
          const isOpen = open.includes(group.id);
          const hasActive = group.items.some((i) => isUnder(pathname, i.to));
          const listId = `nav-group-${group.id}`;
          return (
            <li key={group.id}>
              <button
                type="button"
                className={[styles.groupBtn, hasActive && !isOpen && styles.groupBtnActive]
                  .filter(Boolean)
                  .join(" ")}
                aria-expanded={isOpen}
                aria-controls={listId}
                onClick={() => toggle(group.id)}
              >
                <span className={styles.navIcon}>
                  <group.Icon width="18" height="18" />
                </span>
                <span className={styles.groupLabel}>{group.label}</span>
                <IconChevronDown
                  width="16"
                  height="16"
                  className={isOpen ? `${styles.chevron} ${styles.chevronOpen}` : styles.chevron}
                  aria-hidden
                />
              </button>
              {isOpen && (
                <ul id={listId} className={styles.groupList}>
                  {group.items.map((item) => link(item, true))}
                </ul>
              )}
            </li>
          );
        })}
      </ul>

      <div className={styles.divider} role="presentation" />
      <ul className={styles.navList}>
        <li>
          <button
            type="button"
            className={styles.groupBtn}
            onClick={() => {
              onNavigate?.();
              requestTour();
            }}
          >
            <span className={styles.navIcon}>
              <IconInfo width="18" height="18" />
            </span>
            <span className={styles.groupLabel}>Ver tutorial</span>
          </button>
        </li>
      </ul>
    </nav>
  );
}
