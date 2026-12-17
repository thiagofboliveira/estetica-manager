import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { qk } from "@/lib/query/keys";
import { toast } from "@/ui/ToastContext";
import {
  getPlansOverview,
  setClinicPlan,
  setDefaultPlan,
  setPlanFeature,
  type FeatureKey,
  type PlanClinic,
  type PlansOverview,
} from "@/features/plan-features/planFeaturesApi";
import styles from "./SuperAdminPlansPage.module.css";

const errorText = (err: unknown) =>
  err instanceof Error ? err.message : "Não consegui salvar. Tenta de novo?";

export function SuperAdminPlansPage() {
  const qc = useQueryClient();
  const query = useQuery({ queryKey: qk.superAdminPlans(), queryFn: getPlansOverview });
  const save = (data: PlansOverview) => {
    qc.setQueryData(qk.superAdminPlans(), data);
    // O super admin também abre a visão da clínica: deixa o próprio menu em dia.
    qc.invalidateQueries({ queryKey: qk.planFeatures() });
  };

  const toggle = useMutation({
    mutationFn: (v: { planId: string; feature: FeatureKey; enabled: boolean }) =>
      setPlanFeature(v.planId, v.feature, v.enabled),
    onSuccess: save,
    onError: (err) => toast.error(errorText(err)),
  });
  const makeDefault = useMutation({
    mutationFn: (planId: string) => setDefaultPlan(planId),
    onSuccess: (data) => {
      save(data);
      toast.success("Plano padrão atualizado.");
    },
    onError: (err) => toast.error(errorText(err)),
  });

  const data = query.data;

  return (
    <div className={styles.container}>
      <h1 className={styles.title}>Planos e funcionalidades</h1>
      <p className={styles.subtitle}>
        Escolha o que cada plano libera. Vale na hora para todas as clínicas do plano.
      </p>

      {query.isError && <div className={styles.error}>{errorText(query.error)}</div>}
      {query.isLoading && <div className={styles.empty}>Carregando planos...</div>}

      {data && (
        <>
          <div className={styles.plans}>
            {data.plans.map((plan) => (
              <section key={plan.id} className={styles.plan} aria-labelledby={`plan-${plan.id}`}>
                <header className={styles.planHeader}>
                  <div>
                    <h2 id={`plan-${plan.id}`} className={styles.planName}>
                      {plan.name}
                    </h2>
                    <p className={styles.planMeta}>
                      {plan.clinics_count === 1 ? "1 clínica" : `${plan.clinics_count} clínicas`}
                      {plan.description ? ` · ${plan.description}` : ""}
                    </p>
                  </div>
                  {plan.is_default ? (
                    <span className={styles.badge}>Padrão das clínicas novas</span>
                  ) : (
                    <button
                      type="button"
                      className={styles.secondaryBtn}
                      disabled={makeDefault.isPending}
                      onClick={() => makeDefault.mutate(plan.id)}
                    >
                      Usar como padrão
                    </button>
                  )}
                </header>

                <ul className={styles.features}>
                  {data.features.map((f) => {
                    const enabled = plan.features[f.key] !== false;
                    const id = `feat-${plan.id}-${f.key}`;
                    return (
                      <li key={f.key}>
                        <label htmlFor={id} className={styles.feature}>
                          <input
                            id={id}
                            type="checkbox"
                            className={styles.switch}
                            checked={enabled}
                            disabled={toggle.isPending}
                            onChange={(e) =>
                              toggle.mutate({
                                planId: plan.id,
                                feature: f.key,
                                enabled: e.target.checked,
                              })
                            }
                          />
                          <span>
                            <span className={styles.featureName}>{f.name}</span>
                            <span className={styles.featureDesc}>{f.description}</span>
                          </span>
                        </label>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}
          </div>

          <h2 className={styles.section}>Plano de cada clínica</h2>
          <p className={styles.subtitle}>
            Trocar o plano muda só as funcionalidades. O preço e a cobrança continuam os mesmos.
          </p>
          {data.clinics.length === 0 ? (
            <div className={styles.empty}>Nenhuma clínica cadastrada.</div>
          ) : (
            <ul className={styles.clinics}>
              {data.clinics.map((c) => (
                <ClinicPlanRow key={c.id} clinic={c} data={data} onSaved={save} />
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

function ClinicPlanRow({
  clinic,
  data,
  onSaved,
}: {
  clinic: PlanClinic;
  data: PlansOverview;
  onSaved: (d: PlansOverview) => void;
}) {
  const [planId, setPlanId] = useState(clinic.plan_id);
  const change = useMutation({
    mutationFn: () => setClinicPlan(clinic.id, planId),
    onSuccess: (d) => {
      onSaved(d);
      toast.success(`${clinic.name} agora está no plano escolhido.`);
    },
    onError: (err) => toast.error(errorText(err)),
  });

  const current = data.plans.find((p) => p.id === clinic.plan_id);
  const next = data.plans.find((p) => p.id === planId);
  // O que a clínica perde se a troca for salva: aviso antes de confirmar.
  const losing = data.features.filter(
    (f) => current?.features[f.key] !== false && next?.features[f.key] === false,
  );
  const selectId = `clinic-plan-${clinic.id}`;

  return (
    <li className={styles.clinic}>
      <label htmlFor={selectId} className={styles.clinicName}>
        {clinic.name}
        {!clinic.is_active && <span className={styles.muted}> (inativa)</span>}
        {!clinic.has_subscription && (
          <span className={styles.muted}> · sem assinatura ainda, usa o plano padrão</span>
        )}
      </label>
      <div className={styles.clinicActions}>
        <select
          id={selectId}
          className={styles.select}
          value={planId}
          onChange={(e) => setPlanId(e.target.value)}
        >
          {data.plans.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        {planId !== clinic.plan_id && (
          <button
            type="button"
            className={styles.primaryBtn}
            disabled={change.isPending}
            onClick={() => change.mutate()}
          >
            Salvar
          </button>
        )}
      </div>
      {planId !== clinic.plan_id && losing.length > 0 && (
        <p className={styles.warning}>
          A clínica deixa de ver: {losing.map((f) => f.name).join(", ")}. Os dados ficam guardados.
        </p>
      )}
    </li>
  );
}
