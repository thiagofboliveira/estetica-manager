import { describe, expect, it } from "vitest";
import { instagramUrl, mapsUrl, normalizeInstagramHandle } from "./profileLinks";

describe("normalizeInstagramHandle", () => {
  it("aceita com ou sem @ e apara espaços", () => {
    expect(normalizeInstagramHandle(" @dra.camila_1 ")).toBe("dra.camila_1");
    expect(normalizeInstagramHandle("camila")).toBe("camila");
  });
  it("recusa vazio, caracteres inválidos e mais de 30", () => {
    expect(normalizeInstagramHandle("")).toBeNull();
    expect(normalizeInstagramHandle(null)).toBeNull();
    expect(normalizeInstagramHandle("a b")).toBeNull();
    expect(normalizeInstagramHandle("javascript:alert(1)")).toBeNull();
    expect(normalizeInstagramHandle("a/../b")).toBeNull();
    expect(normalizeInstagramHandle("x".repeat(31))).toBeNull();
    expect(normalizeInstagramHandle("x".repeat(30))).toBe("x".repeat(30));
  });
});

describe("instagramUrl", () => {
  it("monta o link só com handle válido", () => {
    expect(instagramUrl("@camila")).toBe("https://www.instagram.com/camila");
    expect(instagramUrl("//evil.com")).toBeNull();
  });
});

describe("mapsUrl", () => {
  it("codifica o endereço", () => {
    expect(mapsUrl("Rua A, 10 & Cia")).toBe(
      "https://www.google.com/maps/search/?api=1&query=Rua%20A%2C%2010%20%26%20Cia",
    );
  });
  it("sem endereço, sem link", () => {
    expect(mapsUrl("  ")).toBeNull();
    expect(mapsUrl(undefined)).toBeNull();
  });
});
