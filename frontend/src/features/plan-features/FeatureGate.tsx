import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { FeatureKey } from "./planFeaturesApi";
import { usePlanFeatures } from "./usePlanFeatures";
import styles from "./FeatureGate.module.css";

const FEATURE_LABEL: Record<FeatureKey, string> = {
  stock: "Estoque e insumos",
  vip_club: "Clube VIP e fidelidade",
};

/** Página inteira que só aparece se o plano da clínica liberar. */
export function FeatureGate({ feature, children }: { feature: FeatureKey; children: ReactNode }) {
  const { isEnabled, planName } = usePlanFeatures();
  if (isEnabled(feature)) return <>{children}</>;
  return (
    <section className={styles.box} aria-labelledby="feature-gate-title">
      <h1 id="feature-gate-title" className={styles.title}>
        {FEATURE_LABEL[feature]} não faz parte do seu plano
      </h1>
      <p className={styles.text}>
        {planName ? `Seu plano atual é o ${planName}. ` : ""}
        Fale com o suporte da Lumina se quiser liberar esta funcionalidade.
      </p>
      <Link to="/dashboard" className={styles.link}>
        Voltar para o início
      </Link>
    </section>
  );
}
