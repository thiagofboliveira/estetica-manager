import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { CURRENT_TERMS_VERSION } from "@/features/legal/TermsAcceptanceModal";

const auth = { user: null as null | Record<string, unknown> };
vi.mock("@/lib/auth/AuthContext", () => ({ useAuth: () => auth }));
vi.mock("@/lib/auth/impersonation", () => ({ getImpersonationState: () => ({ isImpersonating: false }) }));

const { ProductTour } = await import("./ProductTour");
const { requestTour, tourStatus } = await import("./tour");

const professional = { id: "u1", role: "admin", terms_accepted: true, terms_version: CURRENT_TERMS_VERSION };

function mount(path = "/dashboard") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ProductTour />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  localStorage.clear();
  auth.user = professional;
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const wait = () => act(() => vi.advanceTimersByTimeAsync(1000));

describe("ProductTour", () => {
  it("no primeiro acesso ao Início pergunta se quer o tour", async () => {
    mount();
    await wait();
    expect(screen.getByRole("dialog", { name: "Tutorial" })).toBeTruthy();
    expect(screen.getByText("Quer um tour de 1 minuto?")).toBeTruthy();
  });

  it("'Agora não' não pergunta de novo", async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    const { unmount } = mount();
    await wait();
    await user.click(screen.getByRole("button", { name: "Agora não" }));
    expect(tourStatus("u1")).toBe("skipped");
    unmount();
    mount();
    await wait();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("percorre os 5 passos e termina em 'Começar a configurar'", async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    mount();
    await wait();
    await user.click(screen.getByRole("button", { name: "Ver o tour" }));
    for (let i = 1; i < 5; i++) {
      expect(screen.getByText(`${i} de 5`)).toBeTruthy();
      await user.click(screen.getByRole("button", { name: "Próximo" }));
    }
    expect(screen.getByText("5 de 5")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Começar a configurar" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(tourStatus("u1")).toBe("done");
  });

  it("não aparece para a conta da plataforma nem antes de aceitar os termos", async () => {
    auth.user = { ...professional, role: "superadmin" };
    const { unmount } = mount();
    await wait();
    expect(screen.queryByRole("dialog")).toBeNull();
    unmount();
    auth.user = { ...professional, terms_accepted: false };
    mount();
    await wait();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("'Ver tutorial' reabre mesmo depois de pular", async () => {
    localStorage.setItem("lumina_tour_v1:u1", "skipped");
    mount("/agenda");
    await wait();
    expect(screen.queryByRole("dialog")).toBeNull();
    act(() => requestTour());
    expect(await screen.findByText("1 de 5")).toBeTruthy();
  });

  it("'Ver tutorial' funciona também na conta da plataforma", async () => {
    auth.user = { ...professional, role: "superadmin" };
    mount();
    await wait();
    expect(screen.queryByRole("dialog")).toBeNull();
    act(() => requestTour());
    expect(await screen.findByText("1 de 5")).toBeTruthy();
  });

  it("com a configuração concluída, o último passo diz que já está configurada", async () => {
    const done = document.createElement("section");
    done.setAttribute("data-tour", "checklist-done");
    done.getBoundingClientRect = () =>
      ({ top: 400, left: 20, width: 300, height: 120, right: 320, bottom: 520, x: 20, y: 400, toJSON: () => ({}) }) as DOMRect;
    document.body.appendChild(done);
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    mount();
    act(() => requestTour());
    await screen.findByText("1 de 5");
    for (let i = 1; i < 5; i++) await user.click(screen.getByRole("button", { name: "Próximo" }));
    await wait();
    expect(screen.getByText("Sua clínica já está configurada")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Entendi" }));
    expect(tourStatus("u1")).toBe("done");
    done.remove();
  });
});

