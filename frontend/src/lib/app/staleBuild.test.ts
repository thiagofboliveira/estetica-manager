import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { isStaleBuildError, reloadOnceForNewVersion } from "./staleBuild";

describe("isStaleBuildError", () => {
  it("reconhece as mensagens de Chrome, Firefox e Safari", () => {
    expect(isStaleBuildError(new TypeError("Failed to fetch dynamically imported module: https://x/assets/A-1.js"))).toBe(true);
    expect(isStaleBuildError(new TypeError("error loading dynamically imported module"))).toBe(true);
    expect(isStaleBuildError(new TypeError("Importing a module script failed."))).toBe(true);
    expect(isStaleBuildError(new Error("Cannot read properties of undefined"))).toBe(false);
  });
});

describe("reloadOnceForNewVersion", () => {
  const reload = vi.fn();
  beforeEach(() => {
    sessionStorage.clear();
    reload.mockReset();
    vi.stubGlobal("location", { ...window.location, reload });
  });
  afterEach(() => vi.unstubAllGlobals());

  it("recarrega uma vez e não entra em laço", () => {
    expect(reloadOnceForNewVersion(1_000_000)).toBe(true);
    expect(reloadOnceForNewVersion(1_005_000)).toBe(false);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("volta a recarregar depois do intervalo", () => {
    reloadOnceForNewVersion(1_000_000);
    expect(reloadOnceForNewVersion(1_040_000)).toBe(true);
    expect(reload).toHaveBeenCalledTimes(2);
  });
});
