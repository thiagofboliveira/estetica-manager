/**
 * "Ver como" de Super Admin. A identidade efetiva é decidida no SERVIDOR.
 *
 * Fluxo:
 *  1. Super Admin clica em "Entrar como X"
 *  2. POST /super-admin/impersonation registra a auditoria (e valida o alvo)
 *  3. O alvo fica em sessionStorage e o client HTTP passa a mandar
 *     `X-Impersonate-User: <id>` em toda chamada autenticada
 *  4. O backend só honra o header se o JWT for de Super Admin (senão 403)
 *  5. "Sair da visão" apaga o alvo; o token nunca foi trocado
 *
 * Antes, fora do dev, o botão só gravava o nome no sessionStorage e a API
 * seguia devolvendo os dados do próprio Super Admin — a tela dizia "visão
 * de X" e mostrava outra coisa.
 */

const IMPERSONATION_KEY = "estetica.impersonation.token";
const ORIGINAL_USER_KEY = "estetica.impersonation.originalUser";
const ORIGINAL_USER_ID_KEY = "estetica.impersonation.originalUserId";

export interface ImpersonationState {
  isImpersonating: boolean;
  originalUserName: string | null;
  targetUserName: string | null;
  /** true quando o superadmin impersona a si mesmo (mesma conta, outra clínica). */
  isSelfImpersonation: boolean;
}

export function getImpersonationState(): ImpersonationState {
  const imp = sessionStorage.getItem(IMPERSONATION_KEY);
  const originalUser = sessionStorage.getItem(ORIGINAL_USER_KEY);
  const originalUserId = sessionStorage.getItem(ORIGINAL_USER_ID_KEY);
  if (!imp) {
    return { isImpersonating: false, originalUserName: null, targetUserName: null, isSelfImpersonation: false };
  }
  try {
    const data = JSON.parse(imp) as { targetName: string; targetUserId?: string };
    return {
      isImpersonating: true,
      originalUserName: originalUser,
      targetUserName: data.targetName,
      isSelfImpersonation: !!data.targetUserId && data.targetUserId === originalUserId,
    };
  } catch {
    return { isImpersonating: false, originalUserName: null, targetUserName: null, isSelfImpersonation: false };
  }
}

export const IMPERSONATE_HEADER = "X-Impersonate-User";

/** Header a anexar em chamadas autenticadas; vazio fora da visão. */
export function impersonationHeaders(): Record<string, string> {
  const imp = sessionStorage.getItem(IMPERSONATION_KEY);
  if (!imp) return {};
  try {
    const { targetUserId } = JSON.parse(imp) as { targetUserId?: string };
    return targetUserId ? { [IMPERSONATE_HEADER]: targetUserId } : {};
  } catch {
    return {};
  }
}

export async function startImpersonation(
  userId: string,
  targetName: string,
  originalUserName: string,
  originalUserId: string,
): Promise<void> {
  // Import tardio: o client HTTP importa este módulo (evita ciclo).
  const { api } = await import("@/lib/http/client");
  // Registra e valida no servidor ANTES de mudar o estado local: se o alvo não
  // existir ou a conta não for Super Admin, nada muda na tela.
  await api.post("/super-admin/impersonation", { target_user_id: userId });

  sessionStorage.setItem(ORIGINAL_USER_KEY, originalUserName);
  sessionStorage.setItem(ORIGINAL_USER_ID_KEY, originalUserId);
  sessionStorage.setItem(IMPERSONATION_KEY, JSON.stringify({ targetName, targetUserId: userId }));
  await clearCachedData();
}

/** Trocar de identidade invalida tudo: dado em cache é de outra pessoa. */
async function clearCachedData(): Promise<void> {
  const { queryClient } = await import("@/lib/query/client");
  queryClient.clear();
}

export function stopImpersonation(): void {
  sessionStorage.removeItem(ORIGINAL_USER_KEY);
  sessionStorage.removeItem(ORIGINAL_USER_ID_KEY);
  sessionStorage.removeItem(IMPERSONATION_KEY);
  void clearCachedData();
}
