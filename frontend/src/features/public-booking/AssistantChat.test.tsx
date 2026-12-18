import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { PublicProfessionalInfo } from "./api";

const sendQuestion = vi.fn();
const trackChatEvent = vi.fn();
vi.mock("./api", () => ({
  publicBookingApi: {
    sendQuestion: (...a: unknown[]) => sendQuestion(...a),
    trackChatEvent: (...a: unknown[]) => trackChatEvent(...a),
  },
}));

const { AssistantChat } = await import("./AssistantChat");

const profile: PublicProfessionalInfo = {
  name: "Dra. Ana",
  slug: "dra-ana",
  bio: null,
  clinic_name: "Clínica Bela",
  whatsapp: "5531987654321",
  booking_open: true,
  procedures: [
    { id: "p1", name: "Limpeza de pele", price: "250.00", return_interval_days: 30, session_plan: "SINGLE" },
  ],
  faqs: [],
};

beforeEach(() => {
  sendQuestion.mockReset().mockResolvedValue({ ok: true });
  trackChatEvent.mockReset().mockResolvedValue(undefined);
});
afterEach(cleanup);

describe("AssistantChat", () => {
  it("abre com a saudação e registra o evento", async () => {
    render(<AssistantChat slug="dra-ana" profile={profile} onBook={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    expect(screen.getByText(/assistente virtual de Clínica Bela/)).toBeTruthy();
    expect(trackChatEvent).toHaveBeenCalledWith("dra-ana", expect.objectContaining({ name: "assistant_opened" }));
  });

  it("do serviço até o agendamento chama onBook com o procedimento", async () => {
    const onBook = vi.fn();
    render(<AssistantChat slug="dra-ana" profile={profile} onBook={onBook} />);
    await userEvent.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    await userEvent.click(screen.getByRole("button", { name: "Preços e serviços" }));
    await userEvent.click(screen.getByRole("button", { name: /Limpeza de pele/ }));
    await userEvent.click(screen.getByRole("button", { name: "Ver horários e agendar" }));
    expect(onBook).toHaveBeenCalledWith("p1");
    expect(trackChatEvent).toHaveBeenCalledWith(
      "dra-ana",
      expect.objectContaining({ name: "assistant_booking_clicked", procedure_id: "p1" }),
    );
  });

  it("dúvida escrita é enviada e o chat oferece o WhatsApp", async () => {
    render(<AssistantChat slug="dra-ana" profile={profile} onBook={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    await userEvent.type(screen.getByLabelText("Escreva sua dúvida"), "Faz em gestante?");
    await userEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect(sendQuestion).toHaveBeenCalledWith("dra-ana", "Faz em gestante?", null);
    expect(await screen.findByText(/Anotei e avisei a profissional/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Mandar no WhatsApp" })).toBeTruthy();
  });
});
