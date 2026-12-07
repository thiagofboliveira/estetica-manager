/**
 * Utilitário de compressão e redimensionamento de imagens no client (navegador).
 * Converte imagens de alta resolução (câmera do celular) em fotos leves (~100-200KB)
 * preservando a nitidez necessária para avaliação dermatológica e estética.
 */

export async function compressImage(
  file: File,
  maxDimension: number = 1280,
  quality: number = 0.82,
  /** Recorta o centro em quadrado (foto de perfil). */
  square: boolean = false
): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Erro ao ler o arquivo de imagem."));
    reader.onload = (e) => {
      const img = new Image();
      img.onerror = () => reject(new Error("Erro ao carregar a imagem."));
      img.onload = () => {
        let width = img.width;
        let height = img.height;
        // Origem do recorte quadrado central (sem recorte: a imagem inteira).
        const side = Math.min(img.width, img.height);
        const sx = square ? Math.round((img.width - side) / 2) : 0;
        const sy = square ? Math.round((img.height - side) / 2) : 0;
        if (square) {
          width = side;
          height = side;
        }

        if (width > maxDimension || height > maxDimension) {
          if (width > height) {
            height = Math.round((height * maxDimension) / width);
            width = maxDimension;
          } else {
            width = Math.round((width * maxDimension) / height);
            height = maxDimension;
          }
        }

        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;

        const ctx = canvas.getContext("2d");
        if (!ctx) {
          reject(new Error("Não foi possível criar o contexto 2D para a imagem."));
          return;
        }

        // Suavização bicúbica para manter a qualidade de textura de pele
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = "high";
        if (square) {
          ctx.drawImage(img, sx, sy, side, side, 0, 0, width, height);
        } else {
          ctx.drawImage(img, 0, 0, width, height);
        }

        // Tenta WebP primeiro; se não for suportado, faz fallback para JPEG
        let dataUrl = canvas.toDataURL("image/webp", quality);
        if (!dataUrl.startsWith("data:image/webp")) {
          dataUrl = canvas.toDataURL("image/jpeg", quality);
        }

        resolve(dataUrl);
      };

      img.src = e.target?.result as string;
    };

    reader.readAsDataURL(file);
  });
}
