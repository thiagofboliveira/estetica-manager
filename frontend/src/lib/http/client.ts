import { impersonationHeaders } from "@/lib/auth/impersonation";
import { getSessionToken, refreshSessionToken, signOutSession } from "@/lib/auth/session";

const BASE = import.meta.env.VITE_API_URL;

export class ApiError extends Error {
  status: number;
  code: string | undefined;
  details: unknown;

  constructor(status: number, code: string | undefined, message: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export type Opts = RequestInit & { headers?: Record<string, string>; public?: boolean };

/** Deduplica refresh concorrentes: 5 queries paralelas dão 1 refresh, não 5. */
let refreshing: Promise<string | null> | null = null;
async function freshToken(force = false): Promise<string | null> {
  if (!force) {
    const token = await getSessionToken();
    if (token) return token;
  }
  refreshing ??= refreshSessionToken().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function request<T>(path: string, opts: Opts = {}, isRetry = false): Promise<T> {
  const isPublic = Boolean(
    opts.public ||
    path.includes("/public/") ||
    path.includes("/public-card/") ||
    path.startsWith("/public")
  );

  let token: string | null = null;
  if (!isPublic) {
    token = await freshToken();
  } else {
    // Para rotas públicas, nunca bloqueamos no refresh de sessão do Supabase
    token = await getSessionToken().catch(() => null);
  }

  const cleanPath = path.startsWith("/api/v1") ? path.replace(/^\/api\/v1/, "") : path;

  const res = await fetch(`${BASE}${cleanPath}`, {
    ...opts,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(isPublic ? {} : impersonationHeaders()),
      ...opts.headers,
    },
  });

  if (res.status === 401 && !isRetry) {
    if (isPublic) {
      throw new ApiError(401, "UNAUTHENTICATED", "Não autorizado");
    }
    // Uma única tentativa de refresh forçado. Se falhar, é logout de verdade.
    const renewed = await freshToken(true);
    if (renewed) return request<T>(path, opts, true);
    await signOutSession();
    // Guarda o destino: perder o form de venda meio preenchido mata os 30 segundos.
    sessionStorage.setItem("returnTo", location.pathname + location.search);
    location.assign("/login");
    throw new ApiError(401, "UNAUTHENTICATED", "Sessão expirada");
  }


  // UX-02: paywall (ENFORCE_SUBSCRIPTION). Leva a profissional à tela de
  // assinatura em vez de mostrar erro genérico em cada tela. /billing fica
  // fora do paywall no backend, então não há laço.
  if (res.status === 402 && !isPublic && !location.pathname.startsWith("/assinatura")) {
    sessionStorage.setItem("returnTo", location.pathname + location.search);
    location.assign("/assinatura?inativa=1");
    throw new ApiError(402, "SUBSCRIPTION_INACTIVE", "Assinatura inativa");
  }

  if (res.status === 204) return undefined as T;

  const body = await res.json().catch(() => ({}));

  if (!res.ok) {
    let detailMessage: string | undefined;
    if (typeof body.detail === "string") {
      detailMessage = body.detail;
    } else if (Array.isArray(body.detail) && body.detail.length > 0) {
      detailMessage = body.detail[0]?.msg || body.detail[0]?.message;
    }

    throw new ApiError(
      res.status,
      body.code,
      body.message ?? detailMessage ?? "Não consegui salvar. Tenta de novo?",
      body.details ?? body.detail,
    );
  }

  // Valores monetários chegam como string e assim ficam — nunca reviver
  // o JSON convertendo para number aqui.
  return body as T;
}

export const api = {
  get: <T>(p: string, o?: Opts) => request<T>(p, { ...o, method: "GET" }),
  post: <T>(p: string, b: unknown, o?: Opts) =>
    request<T>(p, { ...o, method: "POST", body: JSON.stringify(b) }),
  put: <T>(p: string, b: unknown, o?: Opts) =>
    request<T>(p, { ...o, method: "PUT", body: JSON.stringify(b) }),
  patch: <T>(p: string, b: unknown, o?: Opts) =>
    request<T>(p, { ...o, method: "PATCH", body: JSON.stringify(b) }),
  del: <T>(p: string, o?: Opts) => request<T>(p, { ...o, method: "DELETE" }),
};
