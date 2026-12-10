import { describe, expect, it } from "vitest";
import { firstName } from "./messages";

describe("firstName", () => {
  it("pega só o primeiro nome", () => {
    expect(firstName("Juliana Silva Souza")).toBe("Juliana");
    expect(firstName("  Ana  ")).toBe("Ana");
    expect(firstName("")).toBe("");
    expect(firstName(null)).toBe("");
  });
});
