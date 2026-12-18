import { NavLink } from "react-router-dom";
import { IconCalendar, IconDashboard, IconMenu, IconUsers } from "@/ui/icons";
import { NewMenu } from "./NewMenu";
import styles from "./BottomNav.module.css";

const itemClass = ({ isActive }: { isActive: boolean }) =>
  isActive ? `${styles.item} ${styles.active}` : styles.item;

/** Celular: o uso diário ao alcance do polegar; o resto do menu fica em "Mais". */
export function BottomNav({ onMore }: { onMore: () => void }) {
  return (
    <nav className={styles.bar} aria-label="Atalhos">
      <NavLink to="/dashboard" end className={itemClass} data-tour="inicio">
        <IconDashboard width="22" height="22" />
        <span>Início</span>
      </NavLink>
      <NavLink to="/agenda" className={itemClass} data-tour="agenda">
        <IconCalendar width="22" height="22" />
        <span>Agenda</span>
      </NavLink>
      <NewMenu placement="bottom" />
      <NavLink to="/pacientes" className={itemClass}>
        <IconUsers width="22" height="22" />
        <span>Pacientes</span>
      </NavLink>
      <button type="button" className={styles.item} onClick={onMore} aria-label="Abrir menu" data-tour="mais">
        <IconMenu width="22" height="22" />
        <span>Mais</span>
      </button>
    </nav>
  );
}
