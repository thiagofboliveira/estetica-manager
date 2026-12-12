import { describe, expect, it } from "vitest";
import { QUEUES, parseQueue } from "./queues";

describe("parseQueue", () => {
  it("aceita cada fila conhecida", () => {
    for (const f of QUEUES) expect(parseQueue(f.id)).toBe(f.id);
  });
  it("ausente ou desconhecida cai em retorno", () => {
    expect(parseQueue(null)).toBe("retorno");
    expect(parseQueue("qualquer-coisa")).toBe("retorno");
  });
});
