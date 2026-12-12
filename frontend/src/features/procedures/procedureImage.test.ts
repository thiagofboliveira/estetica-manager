import { describe, expect, it } from "vitest";
import { isUploadedImage } from "./procedureImage";

describe("isUploadedImage", () => {
  it("reconhece foto enviada e separa de link", () => {
    expect(isUploadedImage("data:image/jpeg;base64,AAAA")).toBe(true);
    expect(isUploadedImage("https://exemplo.com/foto.jpg")).toBe(false);
    expect(isUploadedImage("")).toBe(false);
    expect(isUploadedImage(null)).toBe(false);
  });
});
