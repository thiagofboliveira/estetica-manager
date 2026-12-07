import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { usePageParam } from "./usePageParam";

function setup(initial: string, key: { current: string }) {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <MemoryRouter initialEntries={[initial]}>{children}</MemoryRouter>
  );
  return renderHook(
    () => {
      const [page, setPage] = usePageParam(key.current);
      return { page, setPage, search: useLocation().search };
    },
    { wrapper },
  );
}

describe("usePageParam", () => {
  it("abrir ?page=3 mantém a página 3 (não reseta na montagem)", () => {
    const { result } = setup("/pacientes?page=3", { current: "a" });
    expect(result.current.page).toBe(3);
  });

  it("valor inválido cai na página 1", () => {
    expect(setup("/x?page=abc", { current: "a" }).result.current.page).toBe(1);
    expect(setup("/x?page=-2", { current: "a" }).result.current.page).toBe(1);
  });

  it("setPage escreve na URL e página 1 remove o parâmetro", () => {
    const { result } = setup("/x", { current: "a" });
    act(() => result.current.setPage(2));
    expect(result.current.search).toBe("?page=2");
    act(() => result.current.setPage(1));
    expect(result.current.search).toBe("");
  });

  it("mudar o recorte (filtro) volta para a página 1", () => {
    const key = { current: "a" };
    const { result, rerender } = setup("/x?page=3", key);
    key.current = "b";
    rerender();
    expect(result.current.page).toBe(1);
    expect(result.current.search).toBe("");
  });
});
