import styles from "./DashboardSkeleton.module.css";
import home from "./Home.module.css";

/** Mesmo desenho do Início (lucro, fila, hoje), para a tela não pular ao carregar. */
export function DashboardSkeleton() {
  return (
    <div className={home.page} role="status" aria-label="Carregando o Início">
      <div className={`${styles.block} ${styles.heading}`} />
      <div className={`${styles.block} ${styles.strip}`} />
      <div className={home.columns}>
        <div className={home.card}>
          {[0, 1, 2].map((i) => (
            <div key={i} className={`${styles.block} ${styles.row}`} />
          ))}
        </div>
        <div className={home.card}>
          <div className={`${styles.block} ${styles.row}`} />
        </div>
      </div>
    </div>
  );
}
