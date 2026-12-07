import { useCallback, useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";

/**
 * Página atual guardada na URL (`?page=2`): o botão voltar e o link
 * compartilhado mantêm a posição. `resetKey` identifica o recorte
 * (filtros): quando muda, volta à página 1 — mas não na montagem, senão
 * abrir `?page=3` já cairia na 1.
 */
export function usePageParam(resetKey: string, param = "page") {
  const [params, setParams] = useSearchParams();
  const raw = Number(params.get(param));
  const page = Number.isInteger(raw) && raw >= 1 ? raw : 1;

  const setPage = useCallback(
    (next: number) => {
      setParams(
        (prev) => {
          const out = new URLSearchParams(prev);
          if (next <= 1) out.delete(param);
          else out.set(param, String(next));
          return out;
        },
        { replace: false },
      );
    },
    [param, setParams],
  );

  const previousKey = useRef(resetKey);
  useEffect(() => {
    if (previousKey.current === resetKey) return;
    previousKey.current = resetKey;
    setParams(
      (prev) => {
        if (!prev.has(param)) return prev;
        const out = new URLSearchParams(prev);
        out.delete(param);
        return out;
      },
      { replace: true },
    );
  }, [resetKey, param, setParams]);

  return [page, setPage] as const;
}
