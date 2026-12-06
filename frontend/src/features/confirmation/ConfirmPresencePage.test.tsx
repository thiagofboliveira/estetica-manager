import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { ComponentType } from "react";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

const api = vi.hoisted(() => ({ get: vi.fn(), confirm: vi.fn() }));

// react-router-dom não carrega no vitest deste projeto (ESM dentro de CJS).
vi.mock("react-router-dom", () => ({ useParams: () => ({ token: "tok.sig" }) }));
vi.mock("./api", () => ({ confirmationApi: api }));

class FakeApiError extends Error {
  status: number;
  constructor(status: number) {
    super(String(status));
    this.status = status;
  }
}
vi.mock("@/lib/http/client", () => ({ ApiError: FakeApiError }));

let Page: ComponentType;
beforeAll(async () => {
  ({ ConfirmPresencePage: Page } = await import("./ConfirmPresencePage"));
});
beforeEach(() => vi.clearAllMocks());
afterEach(cleanup);

const pending = {
  professional_name: "Dra. Camila",
  professional_phone: "11988887777",
  timezone: "America/Sao_Paulo",
  patient_first_name: "Ana",
  procedure_name: "Limpeza de Pele",
  scheduled_at: "2026-12-07T17:00:00Z",
  state: "PENDING",
  booking_id: null,
  booking_token: null,
};

describe("ConfirmPresencePage (PV-01)", () => {
  it("mostra o atendimento no fuso da profissional e confirma num toque", async () => {
    api.get.mockResolvedValue(pending);
    api.confirm.mockResolvedValue({ ...pending, state: "CONFIRMED" });
    render(<Page />);

    expect(await screen.findByText("Oi, Ana!")).toBeTruthy();
    expect(screen.getByText(/7 de dezembro, às 14:00/)).toBeTruthy();

    await userEvent.click(screen.getByRole("button", { name: "Confirmo minha presença" }));

    expect(api.confirm).toHaveBeenCalledWith("tok.sig");
    expect(await screen.findByText("Presença confirmada")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Confirmo minha presença" })).toBeNull();
  });

  it("link inválido explica sem detalhe técnico", async () => {
    api.get.mockRejectedValue(new FakeApiError(404));
    render(<Page />);
    expect(await screen.findByText(/não é válido/)).toBeTruthy();
  });

  it("atendimento já concluído não oferece confirmar", async () => {
    api.get.mockResolvedValue({ ...pending, state: "UNAVAILABLE" });
    render(<Page />);
    expect(await screen.findByText(/não está mais aguardando/)).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
