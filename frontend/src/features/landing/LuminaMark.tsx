import type { SVGProps } from "react";

type Props = SVGProps<SVGSVGElement> & {
  /** Cor do quadro e da estrela interna. */
  ink?: string;
  /** Cor das linhas douradas. Passe `"none"` para a versão simplificada. */
  gold?: string;
};

/**
 * Símbolo da marca Lumina: quadro arredondado, estrela dourada que toca as
 * bordas e brilho de quatro pontas no centro. Decorativo (`aria-hidden`);
 * o nome "Lumina" sempre aparece em texto ao lado.
 */
export function LuminaMark({ ink = "#2E4D3F", gold = "#C29A56", ...props }: Props) {
  return (
    <svg viewBox="0 0 48 48" fill="none" aria-hidden="true" focusable="false" {...props}>
      <rect x="3" y="3" width="42" height="42" rx="11" stroke={ink} strokeWidth="2.6" />
      {gold !== "none" && (
        <path
          d="M24 3C25.6 13 27 18.5 33 21.2C36.8 22.7 40.6 23.3 45 24C40.6 24.7 36.8 25.3 33 26.8C27 29.5 25.6 35 24 45C22.4 35 21 29.5 15 26.8C11.2 25.3 7.4 24.7 3 24C7.4 23.3 11.2 22.7 15 21.2C21 18.5 22.4 13 24 3Z"
          stroke={gold}
          strokeWidth="1.4"
        />
      )}
      <path
        d="M24 13C25 20 27.5 22.8 35 24C27.5 25.2 25 28 24 35C23 28 20.5 25.2 13 24C20.5 22.8 23 20 24 13Z"
        stroke={ink}
        strokeWidth="2.6"
        strokeLinejoin="round"
      />
    </svg>
  );
}
