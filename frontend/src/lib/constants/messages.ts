export const MESSAGES = {
  RETENTION: {
    WHATSAPP_DEFAULT: "Olá, {{patient_name}}! Tudo bem? Passando para lembrar que já está no período ideal para o seu retorno de {{procedure_name}}. Gostaria de agendar um horário esta semana?",
    WHATSAPP_REENGAGEMENT: "Olá, {{patient_name}}! Tudo bem? Já faz um tempo que não nos vemos por aqui — que tal agendar um horário para cuidar de você?",
    // Quem nunca foi atendida não "ficou um tempo sem vir": é um primeiro contato, não uma reativação.
    WHATSAPP_FIRST_VISIT: "Olá, {{patient_name}}! Tudo bem? Que tal agendar uma avaliação para conhecer os nossos atendimentos e escolher o melhor cuidado para você?",
  }
};

export function fillTemplate(template: string, variables: Record<string, string>) {
  return Object.entries(variables).reduce((acc, [key, value]) => {
    return acc.replace(new RegExp(`{{${key}}}`, "g"), value);
  }, template);
}

/** Primeiro nome para saudar na mensagem ("Oi, Juliana!"), nunca o nome completo. */
export function firstName(fullName: string | null | undefined): string {
  return (fullName ?? "").trim().split(/\s+/)[0] ?? "";
}

/** Mensagem para quem está fora da agenda: "faz um tempo" só para quem já foi atendida. */
export function reengagementMessage(patientName: string, neverTreated: boolean): string {
  const template = neverTreated
    ? MESSAGES.RETENTION.WHATSAPP_FIRST_VISIT
    : MESSAGES.RETENTION.WHATSAPP_REENGAGEMENT;
  return fillTemplate(template, { patient_name: firstName(patientName) });
}
