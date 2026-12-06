import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import styles from "./ConfirmDialog.module.css";

export type ConfirmOptions = {
  title?: string;
  confirmLabel?: string;
  cancelLabel?: string;
  /** Ação destrutiva: botão vermelho. */
  danger?: boolean;
};

type Pending = ConfirmOptions & { message: string; resolve: (v: boolean) => void };

let open: ((message: string, opts?: ConfirmOptions) => Promise<boolean>) | null = null;

/** Substitui `window.confirm`: `if (!(await confirmDialog("..."))) return;` */
export function confirmDialog(message: string, opts: ConfirmOptions = {}): Promise<boolean> {
  if (!open) return Promise.resolve(window.confirm(message));
  const danger = opts.danger ?? /exclu|remov|irrevers|cancelar este|encerrar/i.test(message);
  return open(message, { ...opts, danger });
}

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [pending, setPending] = useState<Pending | null>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);

  open = useCallback(
    (message, opts = {}) => new Promise<boolean>((resolve) => setPending({ message, ...opts, resolve })),
    [],
  );

  const close = useCallback(
    (v: boolean) => {
      pending?.resolve(v);
      setPending(null);
    },
    [pending],
  );

  useEffect(() => {
    if (!pending) return;
    cancelRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [pending, close]);

  return (
    <>
      {children}
      {pending && (
        <div className={styles.backdrop} onClick={() => close(false)}>
          <div
            className={styles.dialog}
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="confirm-title"
            aria-describedby="confirm-msg"
            onClick={(e) => e.stopPropagation()}
          >
            <h2 id="confirm-title" className={styles.title}>
              {pending.title ?? "Confirmar"}
            </h2>
            <p id="confirm-msg" className={styles.message}>
              {pending.message}
            </p>
            <div className={styles.actions}>
              <button ref={cancelRef} type="button" className={styles.btn} onClick={() => close(false)}>
                {pending.cancelLabel ?? "Cancelar"}
              </button>
              <button
                type="button"
                className={`${styles.btn} ${pending.danger ? styles.danger : styles.primary}`}
                onClick={() => close(true)}
              >
                {pending.confirmLabel ?? "Confirmar"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
