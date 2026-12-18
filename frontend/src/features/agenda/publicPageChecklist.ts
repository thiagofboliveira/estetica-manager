/** O que falta na página pública. Só itens que a profissional consegue resolver. */

export type PublicPageGap = {
  key:
    | "photo"
    | "instagram"
    | "address"
    | "policy"
    | "reviews"
    | "services"
    | "whatsapp"
    | "payment"
    | "content";
  label: string;
  /** "services" e "content" resolvem em Procedimentos; o resto, no Personalizar. */
  where: "editor" | "procedures";
};

export type PublicPageFields = {
  avatar_url?: string | null;
  instagram_handle?: string | null;
  address?: string | null;
  cancellation_policy?: string | null;
  reviews_url?: string | null;
  payment_methods?: string | null;
  phone?: string | null;
};

function filled(v: string | null | undefined): boolean {
  return Boolean(v && v.trim());
}

/**
 * servicesCount null = ainda não se sabe (a lista de serviços não carregou): não acusa falta.
 * servicesWithoutContent: serviços sem "como funciona" nem "cuidados depois" — o chat
 * do link não tem o que responder sobre eles (AST-C5).
 */
export function publicPageGaps(
  fields: PublicPageFields,
  servicesCount: number | null,
  servicesWithoutContent: number | null = null,
): PublicPageGap[] {
  const gaps: PublicPageGap[] = [];
  if (servicesCount === 0) {
    gaps.push({ key: "services", label: "Nenhum serviço aparece para a paciente escolher", where: "procedures" });
  }
  if (servicesWithoutContent) {
    gaps.push({
      key: "content",
      label:
        servicesWithoutContent === 1
          ? "1 serviço sem explicação ou cuidados para o chat responder"
          : `${servicesWithoutContent} serviços sem explicação ou cuidados para o chat responder`,
      where: "procedures",
    });
  }
  if (!filled(fields.phone)) {
    gaps.push({ key: "whatsapp", label: "WhatsApp para as pacientes falarem com você", where: "editor" });
  }
  if (!filled(fields.avatar_url)) gaps.push({ key: "photo", label: "Foto ou logo", where: "editor" });
  if (!filled(fields.address)) gaps.push({ key: "address", label: "Endereço (mostra o mapa)", where: "editor" });
  if (!filled(fields.cancellation_policy)) {
    gaps.push({ key: "policy", label: "Política de cancelamento", where: "editor" });
  }
  if (!filled(fields.payment_methods)) {
    gaps.push({ key: "payment", label: "Formas de pagamento", where: "editor" });
  }
  if (!filled(fields.instagram_handle)) gaps.push({ key: "instagram", label: "Instagram", where: "editor" });
  if (!filled(fields.reviews_url)) {
    gaps.push({ key: "reviews", label: "Link das suas avaliações no Google", where: "editor" });
  }
  return gaps;
}
