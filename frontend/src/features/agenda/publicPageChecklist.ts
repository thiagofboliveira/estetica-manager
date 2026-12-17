/** O que falta na página pública. Só itens que a profissional consegue resolver. */

export type PublicPageGap = {
  key: "photo" | "instagram" | "address" | "policy" | "reviews" | "services";
  label: string;
  /** "services" resolve em Procedimentos; o resto, no Personalizar. */
  where: "editor" | "procedures";
};

export type PublicPageFields = {
  avatar_url?: string | null;
  instagram_handle?: string | null;
  address?: string | null;
  cancellation_policy?: string | null;
  reviews_url?: string | null;
};

function filled(v: string | null | undefined): boolean {
  return Boolean(v && v.trim());
}

/** servicesCount null = ainda não se sabe (a lista de serviços não carregou): não acusa falta. */
export function publicPageGaps(
  fields: PublicPageFields,
  servicesCount: number | null,
): PublicPageGap[] {
  const gaps: PublicPageGap[] = [];
  if (servicesCount === 0) {
    gaps.push({ key: "services", label: "Nenhum serviço aparece para a paciente escolher", where: "procedures" });
  }
  if (!filled(fields.avatar_url)) gaps.push({ key: "photo", label: "Foto ou logo", where: "editor" });
  if (!filled(fields.address)) gaps.push({ key: "address", label: "Endereço (mostra o mapa)", where: "editor" });
  if (!filled(fields.cancellation_policy)) {
    gaps.push({ key: "policy", label: "Política de cancelamento", where: "editor" });
  }
  if (!filled(fields.instagram_handle)) gaps.push({ key: "instagram", label: "Instagram", where: "editor" });
  if (!filled(fields.reviews_url)) {
    gaps.push({ key: "reviews", label: "Link das suas avaliações no Google", where: "editor" });
  }
  return gaps;
}
