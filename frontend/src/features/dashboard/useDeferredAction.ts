import { useCallback, useEffect, useRef, useState } from "react";

export const UNDO_MS = 5000;

type Pending = { key: string; label: string; run: () => void };

/**
 * "Desfazer" sem endpoint de estorno: a gravação só acontece depois de alguns
 * segundos. Sair da tela ou trocar de app grava na hora, para nada se perder.
 */
export function useDeferredAction() {
  const [pending, setPending] = useState<Pending | null>(null);
  const ref = useRef<Pending | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const flush = useCallback(() => {
    clearTimeout(timer.current);
    const current = ref.current;
    ref.current = null;
    setPending(null);
    current?.run();
  }, []);

  const schedule = useCallback(
    (action: Pending) => {
      flush();
      ref.current = action;
      setPending(action);
      timer.current = setTimeout(flush, UNDO_MS);
    },
    [flush],
  );

  const undo = useCallback(() => {
    clearTimeout(timer.current);
    ref.current = null;
    setPending(null);
  }, []);

  useEffect(() => {
    const onHide = () => document.visibilityState === "hidden" && flush();
    document.addEventListener("visibilitychange", onHide);
    return () => {
      document.removeEventListener("visibilitychange", onHide);
      flush();
    };
  }, [flush]);

  return { pending, schedule, undo };
}
