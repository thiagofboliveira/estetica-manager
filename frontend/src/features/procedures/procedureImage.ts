/** Mesmo teto do backend (schemas/procedure.py): ~500 KB de base64, folga sobre a foto comprimida. */
export const MAX_UPLOADED_IMAGE_CHARS = 700_000;

/** Foto enviada pela plataforma (data URL), em oposição a um link colado. */
export function isUploadedImage(value: string | null | undefined): boolean {
  return !!value && value.startsWith("data:image/");
}
