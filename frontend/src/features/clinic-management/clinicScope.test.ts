import { describe, expect, it } from "vitest";
import { parseScope, scopeLabel } from "./clinicScope";

describe("filtro de clínica compartilhado", () => {
  it("quem não administra clínica vê sempre só o próprio atendimento", () => {
    expect(parseScope(JSON.stringify({ scope: "clinic" }), false)).toEqual({ scope: "me" });
  });

  it("administradora começa na clínica e mantém a escolha salva", () => {
    expect(parseScope(null, true)).toEqual({ scope: "clinic" });
    expect(parseScope(JSON.stringify({ scope: "me" }), true)).toEqual({ scope: "me" });
    expect(parseScope(JSON.stringify({ scope: "clinic", professional_id: "p2" }), true)).toEqual({
      scope: "clinic",
      professional_id: "p2",
    });
  });

  it("valor estragado volta ao padrão", () => {
    expect(parseScope("{", true)).toEqual({ scope: "clinic" });
    expect(parseScope(JSON.stringify({ scope: "todos" }), true)).toEqual({ scope: "clinic" });
  });

  it("diz de quem são os atendimentos", () => {
    const users = [{ id: "p2", name: "Ana", email: "", role: "professional", is_active: true }];
    expect(scopeLabel({ scope: "clinic" }, users, "p1")).toBe("toda a clínica");
    expect(scopeLabel({ scope: "me" }, users, "p1")).toBe("só você");
    expect(scopeLabel({ scope: "clinic", professional_id: "p1" }, users, "p1")).toBe("só você");
    expect(scopeLabel({ scope: "clinic", professional_id: "p2" }, users, "p1")).toBe("só Ana");
  });
});
