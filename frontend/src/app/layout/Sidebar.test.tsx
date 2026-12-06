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

let Sidebar: ComponentType;
beforeAll(async () => {
  ({ Sidebar } = await import("./Sidebar"));
});
beforeEach(() => {
  localStorage.clear();
  route.pathname = "/agenda";
});
afterEach(cleanup);

const group = (name: string) => screen.getByRole("button", { name });

describe("Sidebar agrupado", () => {
  it("deixa o uso diário solto e os grupos fechados", () => {
    render(<Sidebar />);
    for (const label of ["Início", "Agenda", "Quem chamar hoje?", "Pacientes"]) {
      expect(screen.getByRole("link", { name: label })).toBeTruthy();
    }
    expect(group("Gestão financeira").getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByRole("link", { name: "Financeiro" })).toBeNull();
  });

  it("abre o grupo da página atual sozinho", () => {
    route.pathname = "/estoque";
    render(<Sidebar />);
    expect(group("Cadastros").getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByRole("link", { name: "Estoque & Insumos" })).toBeTruthy();
    expect(group("Gestão financeira").getAttribute("aria-expanded")).toBe("false");
  });

  it("abre e fecha no toque e lembra no aparelho", async () => {
    const { unmount } = render(<Sidebar />);
    await userEvent.click(group("Gestão financeira"));
    expect(screen.getByRole("link", { name: "Simulador de Preço" })).toBeTruthy();
    unmount();

    render(<Sidebar />);
    expect(group("Gestão financeira").getAttribute("aria-expanded")).toBe("true");
    await userEvent.click(group("Gestão financeira"));
    expect(screen.queryByRole("link", { name: "Simulador de Preço" })).toBeNull();
  });
});
