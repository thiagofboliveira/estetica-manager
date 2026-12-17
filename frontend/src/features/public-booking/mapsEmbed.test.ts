import { describe, expect, it } from "vitest";
import { mapsEmbedUrl } from "./profileLinks";

describe("mapsEmbedUrl", () => {
  it("monta o mapa do Google com o endereço codificado", () => {
    expect(mapsEmbedUrl(" Rua das Flores, 100 & Cia ")).toBe(
      "https://www.google.com/maps?q=Rua%20das%20Flores%2C%20100%20%26%20Cia&output=embed",
    );
  });
  it("sem endereço não há mapa", () => {
    expect(mapsEmbedUrl("")).toBeNull();
    expect(mapsEmbedUrl("   ")).toBeNull();
    expect(mapsEmbedUrl(null)).toBeNull();
  });
});
