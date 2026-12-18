import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { ComponentType, ReactNode } from "react";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

const route = vi.hoisted(() => ({ pathname: "/agenda" }));

// react-router-dom não carrega no vitest deste projeto (ESM dentro de CJS).
vi.mock("react-router-dom", () => ({
  useLocation: () => ({ pathname: route.pathname }),
  NavLink: ({
    to,
    children,
    className,
  }: {
    to: string;
    children: ReactNode;
    className: (s: { isActive: boolean }) => string;
  }) => (
    <a href={to} className={className({ isActive: route.pathname === to })}>
      {children}
    </a>
  ),
}));

const plan = vi.hoisted(() => ({ off: [] as string[] }));
vi.mock("@/features/plan-features/usePlanFeatures", () => ({
  usePlanFeatures: () => ({ isEnabled: (k: string) => !plan.off.includes(k) }),
}));

let Sidebar: ComponentType;
beforeAll(async () => {
  ({ Sidebar } = await import("./Sidebar"));
});
beforeEach(() => {
  plan.off = [];
  localStorage.clear();
  route.pathname = "/agenda";
});
afterEach(cleanup);

const group = (name: string) => screen.getByRole("button", { name });

describe("Sidebar agrupado", () => {
  it("deixa o uso diário solto e os grupos fechados", () => {
    render(<Sidebar />);
    for (const label of ["Início", "Agenda", "Relacionamento", "Pacientes"]) {
      expect(screen.getByRole("link", { name: label })).toBeTruthy();
    }
    expect(group("Gestão financeira").getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByRole("link", { name: "Financeiro" })).toBeNull();
  });

  it("abre o grupo da página atual sozinho", () => {
    route.pathname = "/estoque";
    render(<Sidebar />);
    expect(group("Cadastros").getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByRole("link", { name: "Estoque e insumos" })).toBeTruthy();
    expect(group("Gestão financeira").getAttribute("aria-expanded")).toBe("false");
  });

  it("abre e fecha no toque e lembra no aparelho", async () => {
    const { unmount } = render(<Sidebar />);
    await userEvent.click(group("Gestão financeira"));
    expect(screen.getByRole("link", { name: "Simulador de preço" })).toBeTruthy();
    unmount();

    render(<Sidebar />);
    expect(group("Gestão financeira").getAttribute("aria-expanded")).toBe("true");
    await userEvent.click(group("Gestão financeira"));
    expect(screen.queryByRole("link", { name: "Simulador de preço" })).toBeNull();
  });

  it("esconde o que o plano da clínica não libera", async () => {
    plan.off = ["stock", "vip_club"];
    render(<Sidebar />);
    // O grupo continua por causa do "Assistente do link", que não depende de plano.
    await userEvent.click(group("Marketing e fidelidade"));
    expect(screen.getByRole("link", { name: "Assistente do link" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Clube VIP" })).toBeNull();
    await userEvent.click(group("Cadastros"));
    expect(screen.getByRole("link", { name: "Procedimentos" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Estoque & Insumos" })).toBeNull();
  });
});
