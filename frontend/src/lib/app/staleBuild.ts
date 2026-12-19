/**
 * Aba aberta numa versão antiga do app, depois de um deploy: os arquivos das
 * telas mudam de nome (hash) e a tela pedida não existe mais no servidor.
 * O navegador acusa "Failed to fetch dynamically imported module".
 * A cura é recarregar a página uma vez para baixar a versão nova.
 */

const KEY = "lumina:stale-build-reload-at";
/** Não recarrega de novo dentro deste intervalo: evita laço se o erro for outro. */
const COOLDOWN_MS = 30_000;

const PATTERNS = [
  /Failed to fetch dynamically imported module/i,
  /error loading dynamically imported module/i,
  /Importing a module script failed/i,
  /Unable to preload CSS/i,
];

export function isStaleBuildError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String(error ?? "");
  return PATTERNS.some((p) => p.test(message));
}

/** Recarrega uma vez. Devolve false se já recarregou há pouco (aí mostra o erro). */
export function reloadOnceForNewVersion(now: number = Date.now()): boolean {
  let last = 0;
  try {
    last = Number(sessionStorage.getItem(KEY) ?? 0);
  } catch {
    // Sem sessionStorage (modo privado restrito): recarrega mesmo assim.
  }
  if (now - last < COOLDOWN_MS) return false;
  try {
    sessionStorage.setItem(KEY, String(now));
  } catch {
    // idem
  }
  window.location.reload();
  return true;
}
