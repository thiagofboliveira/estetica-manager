/**
 * Origem da visita (medição de aquisição).
 *
 * Na primeira página que a pessoa abre, guardamos de onde ela veio: os
 * parâmetros utm_* do link e o domínio do site anterior (só o domínio). O
 * cadastro público envia isso junto, e o super-admin vê de onde veio cada
 * clínica. Nada aqui identifica a pessoa: é só o rótulo da campanha.
 *
 * Regra: uma visita nova COM utm substitui a anterior (a última campanha que
 * trouxe a pessoa é a que conta); uma visita sem utm não apaga a que já existe.
 * O registro vence em 30 dias.
 */

export type Attribution = {
  utm_source?: string;
  utm_medium?: string;
  utm_campaign?: string;
  utm_content?: string;
  utm_term?: string;
  referrer?: string;
  landing_path?: string;
};

const STORAGE_KEY = "lumina.attribution";
const MAX_AGE_MS = 30 * 24 * 60 * 60 * 1000;
const UTM_KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"] as const;
// Mesmos limites do backend (SignupAttributionInput).
const MAX_LEN: Record<keyof Attribution, number> = {
  utm_source: 100,
  utm_medium: 100,
  utm_campaign: 150,
  utm_content: 150,
  utm_term: 150,
  referrer: 255,
  landing_path: 255,
};

type Stored = { at: number; data: Attribution };

function clip(key: keyof Attribution, value: string): string {
  return value.trim().slice(0, MAX_LEN[key]);
}

/** Domínio do site anterior, ignorando o próprio site. */
function externalReferrer(referrer: string, ownHost: string): string | undefined {
  if (!referrer) return undefined;
  try {
    const host = new URL(referrer).hostname;
    const bare = (h: string) => h.replace(/^www\./, "");
    return host && bare(host) !== bare(ownHost) ? host : undefined;
  } catch {
    return undefined;
  }
}

function readStored(storage: Storage, now: number): Stored | null {
  try {
    const raw = storage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Stored;
    if (typeof parsed?.at !== "number" || now - parsed.at > MAX_AGE_MS) return null;
    return parsed;
  } catch {
    return null;
  }
}

/** Chame uma vez ao carregar o site. Parâmetros injetáveis para teste. */
export function captureAttribution(
  loc: Pick<Location, "search" | "pathname" | "hostname"> = window.location,
  referrer: string = document.referrer,
  storage: Storage = window.localStorage,
  now: number = Date.now(),
): void {
  try {
    const params = new URLSearchParams(loc.search);
    const utm: Attribution = {};
    for (const key of UTM_KEYS) {
      const v = params.get(key);
      if (v && v.trim()) utm[key] = clip(key, v);
    }
    const hasUtm = Object.keys(utm).length > 0;
    const previous = readStored(storage, now);
    if (previous && !hasUtm) return;

    const data: Attribution = { ...utm };
    const ref = externalReferrer(referrer, loc.hostname);
    if (ref) data.referrer = clip("referrer", ref);
    data.landing_path = clip("landing_path", loc.pathname || "/");
    storage.setItem(STORAGE_KEY, JSON.stringify({ at: now, data } satisfies Stored));
  } catch {
    // Navegador sem storage (modo privado restrito): segue sem medir.
  }
}

/** Origem guardada, para enviar no cadastro. `undefined` se não houver. */
export function getAttribution(
  storage: Storage = window.localStorage,
  now: number = Date.now(),
): Attribution | undefined {
  try {
    return readStored(storage, now)?.data;
  } catch {
    return undefined;
  }
}

/** Páginas públicas de marketing cujo acesso vai para o Web Analytics. */
export const ANALYTICS_PATHS = new Set(["/", "/cadastro", "/login", "/como-calculamos", "/termos", "/privacidade"]);

/** Filtro do Web Analytics: só mede as páginas públicas, nunca o app logado. */
export function isTrackedUrl(url: string): boolean {
  try {
    return ANALYTICS_PATHS.has(new URL(url).pathname.replace(/\/+$/, "") || "/");
  } catch {
    return false;
  }
}
