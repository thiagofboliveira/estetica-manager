import { useCallback, useMemo, useSyncExternalStore } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth/AuthContext";
import { api } from "@/lib/http/client";
import type { ClinicScopeValue, ClinicUserItem } from "./ClinicScopeSelector";
import { parseScope } from "./clinicScope";

export { parseScope, scopeLabel } from "./clinicScope";

/**
 * Um só filtro de "de quem são estes atendimentos" para o Início e a Agenda.
 * Antes cada tela guardava o seu: a profissional escolhia "Meu atendimento" na Agenda,
 * voltava ao Início e via a clínica inteira sem saber.
 */
const listeners = new Set<() => void>();
/** Vale nesta aba mesmo sem localStorage (aba anônima no iPhone). */
const memory = new Map<string, string>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function readStored(key: string | null): string | null {
  if (!key) return null;
  if (memory.has(key)) return memory.get(key) ?? null;
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function isClinicAdmin(user: ReturnType<typeof useAuth>["user"]): boolean {
  const isAdmin = user?.role === "admin" || user?.role === "superadmin" || Boolean(user?.is_superuser);
  return Boolean(isAdmin && user?.clinic_id);
}

export function useClinicScope(): [ClinicScopeValue, (value: ClinicScopeValue) => void] {
  const { user } = useAuth();
  const eligible = isClinicAdmin(user);
  const key = user ? `estetica_clinic_scope:${user.id}` : null;
  const raw = useSyncExternalStore(subscribe, () => readStored(key));
  const value = useMemo(() => parseScope(raw, eligible), [raw, eligible]);
  const setValue = useCallback(
    (next: ClinicScopeValue) => {
      if (!key) return;
      const raw = JSON.stringify(next);
      memory.set(key, raw);
      try {
        localStorage.setItem(key, raw);
      } catch {
        // Sem armazenamento: a escolha vale até recarregar a página.
      }
      listeners.forEach((l) => l());
    },
    [key],
  );
  return [value, setValue];
}

/** Equipe da clínica (mesma consulta do seletor, cache compartilhado). */
export function useClinicUsers() {
  const { user } = useAuth();
  const eligible = isClinicAdmin(user);
  return useQuery<ClinicUserItem[]>({
    queryKey: ["clinic", "users", user?.clinic_id],
    queryFn: () => api.get<ClinicUserItem[]>("/users"),
    enabled: eligible,
    staleTime: 5 * 60 * 1000,
  });
}
