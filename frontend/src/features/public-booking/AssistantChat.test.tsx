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

  it("quem chega pelo link do WhatsApp já encontra o chat aberto", () => {
    window.history.pushState({}, "", "/agenda/dra-ana?origem=whatsapp");
    render(<AssistantChat slug="dra-ana" profile={profile} onBook={() => {}} />);
    expect(screen.getByRole("dialog", { name: "Chat de dúvidas" })).toBeTruthy();
    expect(trackChatEvent).toHaveBeenCalledWith("dra-ana", expect.objectContaining({ name: "assistant_opened", origin: "whatsapp" }));
    window.history.pushState({}, "", "/");
  });

  it("\"Nenhuma dessas opções\" leva à caixa de dúvida e só então oferece o WhatsApp", async () => {
    window.history.pushState({}, "", "/agenda/dra-ana");
    const user = userEvent.setup();
    render(<AssistantChat slug="dra-ana" profile={profile} onBook={() => {}} />);
    expect(screen.queryByRole("dialog")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    expect(screen.queryByRole("button", { name: /WhatsApp/ })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Nenhuma dessas opções" }));
    expect(document.activeElement).toBe(screen.getByRole("textbox", { name: "Escreva sua dúvida" }));
    expect(screen.getByRole("button", { name: "Falar com a profissional no WhatsApp" })).toBeTruthy();
  });

  it("com a IA ligada, mostra a resposta automática e leva ao agendamento do serviço citado", async () => {
    window.history.pushState({}, "", "/agendar/dra-ana");
    sendQuestion.mockResolvedValue({
      ok: true,
      answer: { text: "A limpeza custa R$ 250,00.", procedure_id: "p1", can_book: true },
    });
    const onBook = vi.fn();
    const user = userEvent.setup();
    render(<AssistantChat slug="dra-ana" profile={profile} onBook={onBook} />);
    await user.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    await user.type(screen.getByRole("textbox", { name: "Escreva sua dúvida" }), "quanto custa a limpeza?");
    await user.click(screen.getByRole("button", { name: "Enviar" }));
    expect(await screen.findByText("A limpeza custa R$ 250,00.")).toBeTruthy();
    expect(screen.getByText("Resposta automática")).toBeTruthy();
    expect(screen.queryByText(/Anotei e avisei/)).toBeNull();
    await user.click(screen.getByRole("button", { name: "Ver horários e agendar" }));
    expect(onBook).toHaveBeenCalledWith("p1");
  });

  it("depois de ir para os horários, reabrir o chat mostra os assuntos de novo", async () => {
    window.history.pushState({}, "", "/agendar/dra-ana");
    const user = userEvent.setup();
    render(<AssistantChat slug="dra-ana" profile={profile} onBook={() => {}} />);
    await user.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    await user.click(screen.getByRole("button", { name: "Ver horários e agendar" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    expect(screen.getByRole("button", { name: "Nenhuma dessas opções" })).toBeTruthy();
  });

  it("ao reabrir o chat, rola até o fim para os botões aparecerem", async () => {
    window.history.pushState({}, "", "/agendar/dra-ana");
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    const user = userEvent.setup();
    render(<AssistantChat slug="dra-ana" profile={profile} onBook={() => {}} />);
    await user.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    await user.click(screen.getByRole("button", { name: "Ver horários e agendar" }));
    scroll.mockClear();
    await user.click(screen.getByRole("button", { name: "Abrir o chat de dúvidas" }));
    expect(scroll).toHaveBeenCalledWith({ block: "end" });
  });
});
