import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { AgendaItem } from "./api";

const mutateAsync = vi.fn();
const getRescheduleMessage = vi.fn();
vi.mock("./hooks", () => ({
  useFreeSlots: () => ({ isPending: false, data: { slots: ["15:00:00", "16:00:00"] } }),
  useScheduleSession: () => ({ mutateAsync, isPending: false }),
  useUpdateBooking: () => ({ mutateAsync, isPending: false }),
}));
vi.mock("./api", () => ({ sessionsApi: { getRescheduleMessage: (id: string) => getRescheduleMessage(id) } }));

const { RescheduleModal } = await import("./RescheduleModal");

const item: AgendaItem = {
  id: "s1",
  type: "SESSION",
  patient_id: "pt1",
  patient_name: "Cecilia Brasileiro",
  patient_phone: "31987654321",
  procedure_id: "p1",
  procedure_name: "Limpeza de pele",
  consent_whatsapp: true,
  scheduled_at: "2026-12-14T17:30:00Z",
  modality: "PRESENCIAL" as AgendaItem["modality"],
  status: "SCHEDULED",
  sequence_number: null,
  total_sessions: null,
  note: null,
  confirmed_at: null,
};

const MSG = "Oi Cecilia! 😊 Sua sessão de Limpeza de pele foi remarcada para amanhã às 15:00. Confirme sua presença por aqui: https://x/confirmar/t 💜";

beforeEach(() => {
  mutateAsync.mockReset().mockResolvedValue({});
  getRescheduleMessage.mockReset().mockResolvedValue({ message: MSG });
});
afterEach(cleanup);

async function reschedule(it: AgendaItem) {
  const user = userEvent.setup();
  render(<RescheduleModal item={it} onClose={() => {}} />);
  await user.click(screen.getByRole("button", { name: "15:00" }));
  await user.click(screen.getByRole("button", { name: "Remarcar" }));
  return user;
}

describe("RescheduleModal", () => {
  it("depois de remarcar, oferece avisar a paciente no WhatsApp com a mensagem pronta", async () => {
    await reschedule(item);
    expect(mutateAsync).toHaveBeenCalledOnce();
    expect(getRescheduleMessage).toHaveBeenCalledWith("s1");
    const link = await screen.findByRole("link", { name: /Enviar no WhatsApp/ });
    const href = link.getAttribute("href") ?? "";
    expect(href.startsWith("https://wa.me/5531987654321")).toBe(true);
    expect(decodeURIComponent(href)).toContain("remarcada para amanhã às 15:00");
    expect(screen.getByText(MSG)).toBeTruthy();
  });

  it("sem consentimento de WhatsApp, copia a mensagem em vez de abrir o WhatsApp", async () => {
    await reschedule({ ...item, consent_whatsapp: false });
    expect(await screen.findByRole("button", { name: "Copiar mensagem" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /WhatsApp/ })).toBeNull();
  });

  it("se a mensagem não vier, a remarcação vale e o modal avisa", async () => {
    getRescheduleMessage.mockRejectedValue(new Error("offline"));
    await reschedule(item);
    expect(await screen.findByText(/Não consegui montar a mensagem/)).toBeTruthy();
  });
});
