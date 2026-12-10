import { describe, expect, it } from "vitest";
import { answerRows, formatAnswer } from "./formatAnswer";
import type { AnamnesisQuestion } from "./api";

const q = (id: string, title: string) => ({ id, title }) as AnamnesisQuestion;

describe("formatAnswer", () => {
  it("traduz sim/não e preserva texto", () => {
    expect(formatAnswer("yes")).toBe("Sim");
    expect(formatAnswer(true)).toBe("Sim");
    expect(formatAnswer("no")).toBe("Não");
    expect(formatAnswer("Látex")).toBe("Látex");
    expect(formatAnswer("")).toBe("Não informado");
    expect(formatAnswer(undefined)).toBe("Não informado");
  });
});

describe("answerRows", () => {
  it("junta pergunta e resposta na ordem do formulário e não perde órfãs", () => {
    const rows = answerRows({ b: "no", a: "yes", z: "x" }, [q("a", "Alergia?"), q("b", "Gestante?")]);
    expect(rows.map((r) => [r.question, r.answer])).toEqual([
      ["Alergia?", "Sim"],
      ["Gestante?", "Não"],
      ["Pergunta removida do modelo", "x"],
    ]);
  });
});
