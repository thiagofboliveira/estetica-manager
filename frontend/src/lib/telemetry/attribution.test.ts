import { describe, expect, it } from "vitest";
import { captureAttribution, getAttribution, isTrackedUrl } from "./attribution";

function memoryStorage(): Storage {
  const m = new Map<string, string>();
  return {
    get length() {
      return m.size;
    },
    clear: () => m.clear(),
    getItem: (k) => m.get(k) ?? null,
    key: (i) => [...m.keys()][i] ?? null,
    removeItem: (k) => void m.delete(k),
    setItem: (k, v) => void m.set(k, v),
  };
}

const loc = (search: string, pathname = "/") => ({ search, pathname, hostname: "www.luminamanager.com" });
const DAY = 24 * 60 * 60 * 1000;

describe("attribution", () => {
  it("guarda utm, domínio de origem e página de entrada", () => {
    const s = memoryStorage();
    captureAttribution(
      loc("?utm_source=instagram&utm_medium=social&utm_campaign=bio"),
      "https://l.instagram.com/?u=https%3A%2F%2Fluminamanager.com",
      s,
      1000,
    );
    expect(getAttribution(s, 2000)).toEqual({
      utm_source: "instagram",
      utm_medium: "social",
      utm_campaign: "bio",
      referrer: "l.instagram.com",
      landing_path: "/",
    });
  });

  it("visita sem utm não apaga a campanha anterior", () => {
    const s = memoryStorage();
    captureAttribution(loc("?utm_source=instagram"), "", s, 1000);
    captureAttribution(loc("", "/cadastro"), "https://www.google.com/", s, 2000);
    expect(getAttribution(s, 3000)?.utm_source).toBe("instagram");
  });

  it("nova campanha substitui a anterior", () => {
    const s = memoryStorage();
    captureAttribution(loc("?utm_source=instagram"), "", s, 1000);
    captureAttribution(loc("?utm_source=whatsapp&utm_campaign=prospeccao"), "", s, 2000);
    expect(getAttribution(s, 3000)).toMatchObject({ utm_source: "whatsapp", utm_campaign: "prospeccao" });
  });

  it("ignora o próprio site como origem e vence em 30 dias", () => {
    const s = memoryStorage();
    captureAttribution(loc(""), "https://luminamanager.com/login", s, 0);
    expect(getAttribution(s, DAY)).toEqual({ landing_path: "/" });
    expect(getAttribution(s, 31 * DAY)).toBeUndefined();
  });

  it("Web Analytics mede só as páginas públicas", () => {
    expect(isTrackedUrl("https://www.luminamanager.com/")).toBe(true);
    expect(isTrackedUrl("https://www.luminamanager.com/cadastro?utm_source=x")).toBe(true);
    expect(isTrackedUrl("https://www.luminamanager.com/pacientes/123")).toBe(false);
    expect(isTrackedUrl("https://www.luminamanager.com/dashboard")).toBe(false);
  });
});
