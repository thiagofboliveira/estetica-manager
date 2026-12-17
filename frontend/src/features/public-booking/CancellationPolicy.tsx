import styles from "./PublicBookingPage.module.css";

/** Política de cancelamento escrita pela profissional. Não aparece se ela não escreveu. */
export function CancellationPolicy({ text }: { text: string | null | undefined }) {
  const policy = text?.trim();
  if (!policy) return null;
  return (
    <div className={styles.policyBox}>
      <h3 className={styles.portfolioTitle}>Política de cancelamento</h3>
      <p className={styles.policyText}>{policy}</p>
    </div>
  );
}
