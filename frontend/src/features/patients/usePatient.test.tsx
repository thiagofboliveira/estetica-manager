import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

const get = vi.fn();
vi.mock("./api", () => ({ patientsApi: { get: (id: string) => get(id) } }));

import { usePatient } from "./hooks";

afterEach(() => {
  cleanup();
  get.mockReset();
});

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
);

describe("usePatient", () => {
  it("sem id não consulta a API (GET /patients/ devolve a lista, não uma paciente)", async () => {
    renderHook(() => usePatient(""), { wrapper });
    await new Promise((r) => setTimeout(r, 20));
    expect(get).not.toHaveBeenCalled();
  });

  it("com id busca a paciente", async () => {
    get.mockResolvedValue({ id: "p1", name: "Ana" });
    const { result } = renderHook(() => usePatient("p1"), { wrapper });
    await waitFor(() => expect(result.current.data).toEqual({ id: "p1", name: "Ana" }));
    expect(get).toHaveBeenCalledWith("p1");
  });
});
