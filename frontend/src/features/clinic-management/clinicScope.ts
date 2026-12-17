import type { ClinicScopeValue, ClinicUserItem } from "./ClinicScopeSelector";

export function parseScope(raw: string | null, eligible: boolean): ClinicScopeValue {
  if (!eligible) return { scope: "me" };
  if (!raw) return { scope: "clinic" };
  try {
    const parsed = JSON.parse(raw) as Partial<ClinicScopeValue>;
    if (parsed.scope !== "me" && parsed.scope !== "clinic") return { scope: "clinic" };
    const professional_id =
      typeof parsed.professional_id === "string" && parsed.professional_id ? parsed.professional_id : undefined;
    return parsed.scope === "clinic" && professional_id
      ? { scope: "clinic", professional_id }
      : { scope: parsed.scope };
  } catch {
    return { scope: "clinic" };
  }
}

/** Texto curto que diz de quem são os atendimentos na tela (só faz sentido para quem administra a clínica). */
export function scopeLabel(value: ClinicScopeValue, users: ClinicUserItem[], myId?: string): string {
  if (value.scope === "me" || (value.professional_id && value.professional_id === myId)) return "só você";
  if (!value.professional_id) return "toda a clínica";
  const name = users.find((u) => u.id === value.professional_id)?.name;
  return name ? `só ${name}` : "outra profissional";
}
