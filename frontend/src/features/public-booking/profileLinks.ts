/** Links do perfil público. Nunca monte href a partir de texto sem passar por aqui. */

const INSTAGRAM_HANDLE = /^[A-Za-z0-9._]{1,30}$/;

/** Handle sem "@" se for válido; senão null (campo vazio também é null). */
export function normalizeInstagramHandle(raw: string | null | undefined): string | null {
  const handle = (raw ?? "").trim().replace(/^@/, "");
  return INSTAGRAM_HANDLE.test(handle) ? handle : null;
}

export function instagramUrl(raw: string | null | undefined): string | null {
  const handle = normalizeInstagramHandle(raw);
  return handle ? `https://www.instagram.com/${handle}` : null;
}

export function mapsUrl(address: string | null | undefined): string | null {
  const text = (address ?? "").trim();
  if (!text) return null;
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(text)}`;
}

/** Mapa embutido do Google (sem chave de API). O endereço vai sempre codificado. */
export function mapsEmbedUrl(address: string | null | undefined): string | null {
  const text = (address ?? "").trim();
  if (!text) return null;
  return `https://www.google.com/maps?q=${encodeURIComponent(text)}&output=embed`;
}
