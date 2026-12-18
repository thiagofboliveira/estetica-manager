import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { ComponentType, ReactNode } from "react";
import { cleanup, render, screen } from "@testing-library/react";

// O .env.local de dev liga VITE_DEV_AUTH, que pula o Supabase; aqui o fluxo é o real.
vi.hoisted(() => {
  vi.stubEnv("VITE_DEV_AUTH", "false");
});

const auth = vi.hoisted(() => ({
  initialize: vi.fn(),
  getSession: vi.fn(),
  exchangeCodeForSession: vi.fn(),
  verifyOtp: vi.fn(),
  onAuthStateChange: vi.fn(() => ({ data: { subscription: { unsubscribe: vi.fn() } } })),
}));

vi.mock("@/lib/auth/supabase", () => ({ supabase: { auth } }));
// react-router-dom não carrega no vitest deste projeto (ESM dentro de CJS).
vi.mock("react-router-dom", () => ({
  Link: ({ children }: { children: ReactNode }) => <a>{children}</a>,
  useNavigate: () => vi.fn(),
}));
vi.mock("@/ui/ThemeToggle", () => ({ ThemeToggle: () => null }));
vi.mock("@/lib/auth/AuthContext", () => ({ useAuth: () => ({ checkAuth: vi.fn() }) }));

let ResetPasswordPage: ComponentType;
beforeAll(async () => {
  ({ ResetPasswordPage } = await import("./ResetPasswordPage"));
});

function openLink(search: string) {
  window.history.replaceState(null, "", `/redefinir-senha${search}`);
  return render(<ResetPasswordPage />);
}

beforeEach(() => {
  vi.clearAllMocks();
});
afterEach(cleanup);

describe("ResetPasswordPage — link de recuperação PKCE", () => {
  it("abre o formulário sem trocar o código de novo (o cliente já trocou ao iniciar)", async () => {
    auth.initialize.mockResolvedValue({ error: null });
    auth.getSession.mockResolvedValue({ data: { session: { access_token: "t" } } });

    openLink("?code=abc");

    expect(await screen.findByRole("button", { name: /salvar|redefinir|atualizar/i })).toBeTruthy();
    expect(auth.exchangeCodeForSession).not.toHaveBeenCalled();
  });

  it("link aberto em outro navegador: explica em português, sem o erro cru do Supabase", async () => {
    const missing = Object.assign(new Error("PKCE code verifier not found in storage."), {
      name: "AuthPKCECodeVerifierMissingError",
    });
    auth.initialize.mockResolvedValue({ error: missing });
    auth.getSession.mockResolvedValue({ data: { session: null } });

    openLink("?code=abc");

    expect(await screen.findByText(/mesmo navegador/i)).toBeTruthy();
    expect(screen.queryByText(/PKCE/)).toBeNull();
  });
});

describe("ResetPasswordPage — link com token_hash (qualquer navegador)", () => {
  it("recuperação: confirma o token e abre o formulário, sem depender do PKCE", async () => {
    auth.verifyOtp.mockResolvedValue({ data: { session: { access_token: "t" } }, error: null });

    openLink("?token_hash=hash123&type=recovery");

    expect(await screen.findByRole("button", { name: /salvar|redefinir|atualizar/i })).toBeTruthy();
    expect(auth.verifyOtp).toHaveBeenCalledWith({ token_hash: "hash123", type: "recovery" });
    expect(auth.initialize).not.toHaveBeenCalled();
    // O token sai da barra de endereço para não ser reusado ao recarregar.
    expect(window.location.search).toBe("");
  });

  it("convite: usa o tipo invite", async () => {
    auth.verifyOtp.mockResolvedValue({ data: { session: { access_token: "t" } }, error: null });

    openLink("?token_hash=abc&type=invite");

    expect(await screen.findByRole("button", { name: /salvar|redefinir|atualizar/i })).toBeTruthy();
    expect(auth.verifyOtp).toHaveBeenCalledWith({ token_hash: "abc", type: "invite" });
  });

  it("token usado ou vencido: mensagem em português, sem o erro cru do Supabase", async () => {
    auth.verifyOtp.mockResolvedValue({
      data: { session: null },
      error: Object.assign(new Error("Token has expired or is invalid"), { name: "AuthApiError" }),
    });

    openLink("?token_hash=velho&type=recovery");

    expect(await screen.findByText(/expirou ou já foi usado/i)).toBeTruthy();
    expect(screen.queryByText(/Token has expired/)).toBeNull();
  });

  it("tipo desconhecido não é confirmado", async () => {
    auth.getSession.mockResolvedValue({ data: { session: null } });

    openLink("?token_hash=x&type=email_change");

    await new Promise((r) => setTimeout(r, 0));
    expect(auth.verifyOtp).not.toHaveBeenCalled();
  });
});
