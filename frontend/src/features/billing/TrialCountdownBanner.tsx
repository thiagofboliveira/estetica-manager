import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { IconClock, IconAlertTriangle, IconArrowRight, IconSparkles } from "@/ui/icons";
import { getSubscriptionStatus } from "./billingApi";
import { accessNotice } from "./accessNotice";
import styles from "./TrialCountdownBanner.module.css";

export function TrialCountdownBanner() {
  const { data: status, isLoading, isError } = useQuery({
    queryKey: ["billing-status"],
    queryFn: getSubscriptionStatus,
    staleTime: 1000 * 60 * 5, // 5 min
  });

  if (isLoading || isError || !status) return null;

  // Passe livre (Super Admin): não há teste nem cobrança a lembrar.
  if (status.is_free_pass) return null;

  // Caso: Período de Teste Grátis Ativo
  if (status.is_trial_active) {
    return (
      <div className={styles.banner} role="status">
        <div className={styles.content}>
          <div className={styles.iconWrapper}>
            <IconClock width="16" height="16" />
          </div>
          <div className={styles.message}>
            <strong>Período de Degustação Grátis:</strong> Restam{" "}
            <strong>{status.days_left_in_trial} {status.days_left_in_trial === 1 ? "dia" : "dias"}</strong>.
            <span className={styles.badge}>
              <IconSparkles width="12" height="12" style={{ display: "inline", verticalAlign: "-2px", marginRight: "3px" }} />
              Inauguração a partir de R$ 50/mês
            </span>
          </div>
        </div>
        <Link to="/assinatura" className={styles.ctaBtn}>
          <span>Garantir Preço Travado</span>
          <IconArrowRight width="14" height="14" />
        </Link>
      </div>
    );
  }

  // Fora do teste: renovação recusada, assinatura encerrada ou teste vencido.
  // Quem está em dia (ou cancelou mas ainda tem período pago) não vê faixa.
  const notice = accessNotice(status);
  if (!notice) return null;

  const cta = (
    <>
      <span>{notice.cta}</span>
      <IconArrowRight width="14" height="14" />
    </>
  );
  return (
    <div className={`${styles.banner} ${styles.bannerWarning}`} role="alert">
      <div className={styles.content}>
        <div className={`${styles.iconWrapper} ${styles.iconWarning}`}>
          <IconAlertTriangle width="16" height="16" />
        </div>
        <div className={styles.message}>{notice.text}</div>
      </div>
      {notice.invoiceUrl ? (
        <a
          href={notice.invoiceUrl}
          target="_blank"
          rel="noopener noreferrer"
          className={`${styles.ctaBtn} ${styles.ctaWarning}`}
        >
          {cta}
        </a>
      ) : (
        <Link to="/assinatura" className={`${styles.ctaBtn} ${styles.ctaWarning}`}>
          {cta}
        </Link>
      )}
    </div>
  );
}
