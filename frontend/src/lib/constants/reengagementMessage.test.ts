import { describe, expect, it } from "vitest";
import { reengagementMessage } from "./messages";

describe("reengagementMessage", () => {
  it("quem já foi atendida: reativação, pelo primeiro nome", () => {
    const msg = reengagementMessage("Juliana Silva Souza", false);
    expect(msg).toContain("Olá, Juliana!");
    expect(msg).toContain("faz um tempo que não nos vemos");
  });

  it("quem nunca foi atendida: primeiro contato, sem 'faz um tempo'", () => {
    const msg = reengagementMessage("Juliana Silva Souza", true);
    expect(msg).toContain("Olá, Juliana!");
    expect(msg).not.toContain("faz um tempo");
    expect(msg).toContain("avaliação");
  });
});
