import { Link } from "react-router-dom";
import { IconClipboard, IconPlus, IconSparkles } from "@/ui/icons";
import styles from "./QuickRegisterCard.module.css";

/** Atalhos de cadastro na home: o que a profissional mais cria no dia a dia. */
export function QuickRegisterCard() {
  return (
    <section className={styles.wrap} aria-label="Cadastros rápidos">
      <h2 className={styles.title}>Cadastros rápidos</h2>
      <div className={styles.actions}>
        <Link to="/procedimentos/novo" className={`${styles.action} tap-target`}>
          <span className={styles.icon}>
            <IconSparkles width="18" height="18" />
          </span>
          <span className={styles.text}>
            <strong>Novo procedimento</strong>
            <span>Preço, custo e ficha técnica</span>
          </span>
          <IconPlus width="16" height="16" />
        </Link>
        <Link to="/anamnese" className={`${styles.action} tap-target`}>
          <span className={styles.icon}>
            <IconClipboard width="18" height="18" />
          </span>
          <span className={styles.text}>
            <strong>Anamnese</strong>
            <span>Adicionar pergunta ou copiar o link da ficha</span>
          </span>
          <IconPlus width="16" height="16" />
        </Link>
      </div>
    </section>
  );
}
