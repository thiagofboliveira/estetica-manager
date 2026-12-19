import { describe, expect, it } from "vitest";
import { groupBySection } from "./EvaluationFields";

describe("groupBySection", () => {
  it("agrupa por seção mantendo a ordem de primeira aparição e a ordem interna", () => {
    const items = [
      { section: "Pele", title: "a" },
      { section: "Plano", title: "b" },
      { section: "Pele", title: "c" },
    ];
    expect(groupBySection(items)).toEqual([
      ["Pele", [items[0], items[2]]],
      ["Plano", [items[1]]],
    ]);
  });

  it("lista vazia não gera seção", () => {
    expect(groupBySection([])).toEqual([]);
  });
});
