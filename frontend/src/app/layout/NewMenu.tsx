import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { IconPlus } from "@/ui/icons";
import styles from "./AppLayout.module.css";

const OPTIONS = [
  { to: "/vendas/nova", label: "Venda" },
  { to: "/procedimentos/novo", label: "Procedimento" },
  { to: "/anamnese", label: "Anamnese (pergunta ou link)" },
];

/** O que mais se cria no dia a dia, num toque só, de qualquer tela. */
export function NewMenu({ placement = "top" }: { placement?: "top" | "bottom" }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointer = (e: PointerEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className={placement === "bottom" ? styles.newMenuBottom : styles.newMenu} ref={ref}>
      <button type="button" className={styles.btnNovaVenda} aria-label="Novo" aria-expanded={open} data-tour="novo"
        onClick={() => setOpen((v) => !v)}>
        <IconPlus width={placement === "bottom" ? "24" : "16"} height={placement === "bottom" ? "24" : "16"} />
        <span>Novo</span>
      </button>
      {open && (
        <div className={styles.newMenuList}>
          {OPTIONS.map((o) => (
            <Link key={o.to} to={o.to} onClick={() => setOpen(false)}>
              {o.label}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
