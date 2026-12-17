import { IconCalendar } from "@/ui/icons";
import styles from "./AgendaUnavailable.module.css";

type Props = {
  /** true quando o servidor respondeu 404 (link errado ou desativado). */
  notFound: boolean;
  onRetry: () => void;
};

/**
 * Quem cai aqui é a PACIENTE, não a profissional: nada de jargão nem caixa de
 * erro solta. Explica o que houve e diz o que fazer em seguida.
 */
export function AgendaUnavailable({ notFound, onRetry }: Props) {
  return (
    <main className={styles.page}>
      <div className={styles.card}>
        <div className={styles.icon} aria-hidden="true">
          <IconCalendar width="26" height="26" />
        </div>
        {notFound ? (
          <>
            <h1 className={styles.title}>Não encontramos esta agenda</h1>
            <p className={styles.text}>
              O link pode ter mudado ou estar incompleto. Peça o link atualizado à sua profissional
              pelo WhatsApp ou pelo Instagram dela.
            </p>
          </>
        ) : (
          <>
            <h1 className={styles.title}>A agenda não carregou</h1>
            <p className={styles.text}>
              Pode ser a conexão. Confira a internet e tente de novo em instantes.
            </p>
            <button type="button" className={`${styles.retry} tap-target`} onClick={onRetry}>
              Tentar de novo
            </button>
          </>
        )}
      </div>
      <p className={styles.brand}>Agendamento online por Lumina</p>
    </main>
  );
}
