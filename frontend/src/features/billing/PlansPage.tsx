import { useState, useEffect } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { TRIAL_DAYS } from "@/features/billing/trial";
import { useAuth } from "@/lib/auth/AuthContext";
import {
  IconSparkles,
  IconCheck,
  IconLock,
  IconCreditCard,
  IconArrowRight,
  IconClock,
} from "@/ui/icons";
import {
  getPlans,
  getSubscriptionStatus,
  createCheckout,
  type BillingCycle,
  type CouponValidation,
  type CheckoutResponse,
} from "./billingApi";
import { CouponInput } from "./CouponInput";
import { firstChargeInfo, freeDaysPhrase } from "./firstCharge";
import { CancelSubscriptionCard } from "./CancelSubscriptionCard";
import { ZERO, money } from "@/lib/money/money";
import { formatBRL, formatPercentRounded } from "@/lib/money/format";
import { couponDurationNote } from "./couponDuration";
import styles from "./PlansPage.module.css";

const CYCLE_DETAILS: Record<
  BillingCycle,
  { name: string; desc: string; badge?: string; isBest?: boolean }
> = {
  MONTHLY: {
    name: "Mensal",
    desc: "Flexibilidade mês a mês, cancele quando desejar.",
  },
  QUARTERLY: {
    name: "Trimestral",
    desc: "Cobrado a cada 3 meses. Mais tranquilidade.",
  },
  YEARLY: {
    name: "Anual",
    desc: "Cobrança anual com o melhor custo-benefício.",
    badge: "Maior economia",
  },
};

const renewalPhrase: Record<BillingCycle, string> = {
  MONTHLY: "renova todo mês",
  QUARTERLY: "renova a cada 3 meses",
  YEARLY: "renova a cada 12 meses",
};

function formatDayMonth(d: Date): string {
  return d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric", timeZone: "UTC" });
}

export function PlansPage() {
  const { user } = useAuth();
  // Dias grátis e data da 1ª cobrança vêm do status real (firstChargeInfo);
  // quem já usou o teste não vê promessa de dias grátis.
  // Depois do checkout a cliente paga na página do Asaas (outra aba): a tela
  // consulta o status até o webhook confirmar, sem ela precisar recarregar.
  const [awaitingPayment, setAwaitingPayment] = useState(false);
  const { data: billing } = useQuery({
    queryKey: ["billing-status"],
    queryFn: getSubscriptionStatus,
    enabled: Boolean(user),
    retry: false,
    refetchInterval: (query) =>
      awaitingPayment && query.state.data?.status !== "ACTIVE" ? 5000 : false,
  });
  // Só o status ACTIVE prova pagamento: em teste grátis `is_subscription_active`
  // já é true antes de pagar e mostraria "confirmado" na hora.
  const paymentConfirmed = awaitingPayment && billing?.status === "ACTIVE";
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const inactive = searchParams.get("inativa") === "1";

  const [selectedCycle, setSelectedCycle] = useState<BillingCycle>("QUARTERLY");
  const [billingType, setBillingType] = useState<"PIX" | "CREDIT_CARD" | "BOLETO">("CREDIT_CARD");
  const [document, setDocument] = useState("");
  const [phone, setPhone] = useState("");
  const [appliedCoupon, setAppliedCoupon] = useState<CouponValidation | null>(null);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [checkoutSuccess, setCheckoutSuccess] = useState<CheckoutResponse | null>(null);
  const [checkoutError, setCheckoutError] = useState<string | null>(null);

  const { data: plans, isLoading, isError } = useQuery({
    queryKey: ["billing-plans"],
    queryFn: getPlans,
  });

  const plan = plans?.[0];

  const chargeInfo = firstChargeInfo(Boolean(user), billing);

  // Restaura ciclo e cupom se o usuário acabou de voltar do login
  useEffect(() => {
    const savedCycle = sessionStorage.getItem("selectedPlanCycle") as BillingCycle | null;
    if (savedCycle && ["MONTHLY", "QUARTERLY", "YEARLY"].includes(savedCycle)) {
      setSelectedCycle(savedCycle);
      sessionStorage.removeItem("selectedPlanCycle");
    }
  }, []);

  function handleSelectCycle(cycle: BillingCycle) {
    setSelectedCycle(cycle);
    // Se mudou o ciclo, limpa cupom caso tenha restrição de ciclo
    if (appliedCoupon) {
      setAppliedCoupon(null);
    }
  }

  const currentCyclePricing = plan?.cycles.find((c) => c.cycle === selectedCycle);

  // Cálculo de valores com ou sem cupom
  const baseTotal = currentCyclePricing ? money(currentCyclePricing.total_amount) : ZERO;
  const finalTotal = appliedCoupon ? money(appliedCoupon.final_amount) : baseTotal;
  const discountAmount = appliedCoupon ? money(appliedCoupon.discount_amount) : ZERO;

  async function handleCheckout(e: React.FormEvent) {
    e.preventDefault();

    // Visitante não vê o formulário (B-02a); por segurança, manda ao cadastro.
    if (!user) {
      navigate("/cadastro");
      return;
    }

    setIsSubmitting(true);
    setCheckoutError(null);

    try {
      const res = await createCheckout({
        cycle: selectedCycle,
        coupon_code: appliedCoupon?.code,
        billing_type: billingType,
        document: document.trim() || undefined,
        phone: phone.trim() || undefined,
      });
      setCheckoutSuccess(res);
      // Em teste grátis a cobrança só vence no fim do teste: não há o que esperar.
      setAwaitingPayment(!res.is_trial_included);
    } catch (err: any) {
      if (err?.status === 401 || err?.status === 403 || err?.code === "UNAUTHENTICATED") {
        setCheckoutError(
          "Sua sessão expirou ou não está autenticada. Acesse sua conta para concluir a assinatura."
        );
      } else {
        setCheckoutError(err?.message || "Não foi possível processar a assinatura. Tente novamente.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  // A conta da plataforma opera o SaaS e não assina: a API recusa o status
  // dela, e o checkout daria erro no fim do formulário.
  if (user?.role === "superadmin") {
    return (
      <div className={styles.container}>
        <div style={{ textAlign: "center", padding: "4rem" }}>
          <p style={{ color: "var(--text-secondary)" }}>
            A conta da plataforma não tem assinatura. Para ver a página como uma cliente, use
            &quot;Entrar como&quot; no Painel SaaS.
          </p>
        </div>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className={styles.container}>
        <div style={{ textAlign: "center", padding: "4rem" }}>
          <p style={{ color: "var(--text-secondary)" }}>Carregando planos de inauguração...</p>
        </div>
      </div>
    );
  }

  if (isError || !plan) {
    return (
      <div className={styles.container}>
        <div style={{ textAlign: "center", padding: "4rem" }}>
          <p style={{ color: "#b4473c" }}>Erro ao carregar os planos. Recarregue a página.</p>
        </div>
      </div>
    );
  }

  // Visualização pós checkout / confirmação
  if (checkoutSuccess) {
    return (
      <div className={styles.container}>
        <div className={styles.successBox}>
          <div className={styles.successIcon}>
            <IconCheck width="32" height="32" />
          </div>
          <h2 className={styles.successTitle}>
            {paymentConfirmed
              ? "Pagamento confirmado!"
              : checkoutSuccess.is_trial_included
                ? "Assinatura registrada!"
                : "Falta pagar para liberar o plano"}
          </h2>
          <p className={styles.successDesc}>
            Seu plano <strong>Lumina Pro ({CYCLE_DETAILS[selectedCycle]?.name})</strong> foi registrado na sua conta.
            {paymentConfirmed ? (
              <>
                <br />
                Recebemos o pagamento e o plano já está liberado.
              </>
            ) : null}
            {!paymentConfirmed && !checkoutSuccess.is_trial_included ? (
              <>
                <br />
                {checkoutSuccess.invoice_url
                  ? billingType === "BOLETO"
                    ? "O acesso é liberado quando o banco confirmar o boleto, o que pode levar até 3 dias úteis. Use o botão abaixo para pagar."
                    : "O acesso é liberado assim que o pagamento for confirmado. Use o botão abaixo para pagar; esta tela atualiza sozinha."
                  : "O acesso só é liberado depois do pagamento. Não conseguimos gerar o link agora: volte e confirme a assinatura de novo em instantes."}
              </>
            ) : null}
            {!paymentConfirmed && checkoutSuccess.is_trial_included ? (
              <>
                <br />
                Até lá você não paga nada. Seu primeiro vencimento está agendado para{" "}
                <strong>{formatDayMonth(new Date(`${checkoutSuccess.first_due_date}T00:00:00Z`))}</strong>.
              </>
            ) : null}
          </p>

          {checkoutSuccess.invoice_url && !paymentConfirmed && (
            <div style={{ marginTop: "1.5rem" }}>
              <a
                href={checkoutSuccess.invoice_url}
                target="_blank"
                rel="noopener noreferrer"
                className={styles.asaasLinkBtn}
              >
                <span>{checkoutSuccess.is_trial_included ? "Ver a fatura no Asaas" : "Pagar agora"}</span>
                <IconArrowRight width="16" height="16" />
              </a>
            </div>
          )}

          <div style={{ marginTop: "2rem" }}>
            <button
              type="button"
              className={styles.submitBtn}
              style={{ background: "transparent", color: "var(--primary)", border: "1px solid var(--primary)" }}
              onClick={() => {
                setCheckoutSuccess(null);
                navigate("/dashboard");
              }}
            >
              Ir para o Início
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.container}>
      {inactive && (
        <div role="alert" style={{ padding: 16, borderRadius: 12, marginBottom: 16, border: "1px solid #b4473c", background: "rgba(180, 71, 60,.08)" }}>
          <strong>Sua assinatura está inativa.</strong> Escolha um plano abaixo para voltar a usar o sistema.
          Seus dados continuam guardados.
        </div>
      )}
      {user && <CancelSubscriptionCard />}
      {/* Header com destaque de inauguração */}
      <div className={styles.header}>
        <div className={styles.promoBadge}>
          <IconSparkles width="16" height="16" />
          <span>{plan.promo_badge}</span>
        </div>
        <h1 className={styles.title}>Garanta sua vaga com preço travado</h1>
        <p className={styles.subtitle}>
          Preço de inauguração garantido por 12 meses para as primeiras clínicas. Escolha o ciclo ideal para você.
        </p>
        {chargeInfo?.trialRunning && (
          <div className={styles.trialBannerBox}>
            <IconClock width="18" height="18" />
            <span>
              {user
                ? `Você ainda tem ${freeDaysPhrase(chargeInfo.daysLeft)}: assinar agora não cobra nada hoje.`
                : `${freeDaysPhrase(chargeInfo.daysLeft)}, sem cobrança imediata.`}{" "}
              Sem fidelidade: cancele quando quiser.
            </span>
          </div>
        )}
      </div>

      {/* Grid com os 3 Ciclos de Assinatura */}
      <div className={styles.cardsGrid}>
        {plan.cycles.map((cycleItem) => {
          const isSelected = selectedCycle === cycleItem.cycle;
          const meta = CYCLE_DETAILS[cycleItem.cycle];
          const hasDiscount = Number(cycleItem.savings_percentage) > 0;

          return (
            <div
              key={cycleItem.cycle}
              className={`${styles.card} ${isSelected ? styles.cardSelected : ""} ${
                meta?.isBest ? styles.featuredCard : ""
              }`}
              onClick={() => handleSelectCycle(cycleItem.cycle)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  handleSelectCycle(cycleItem.cycle);
                }
              }}
            >
              {meta?.badge && (
                <div
                  className={`${styles.cardBadge} ${
                    meta.isBest ? styles.cardBadgeBest : ""
                  }`}
                >
                  {meta.badge}
                </div>
              )}

              <div className={styles.cardHeader}>
                <h2 className={styles.cycleName}>{meta?.name || cycleItem.cycle}</h2>
                <p className={styles.cycleDescription}>{meta?.desc}</p>
              </div>

              <div className={styles.pricingSection}>
                <div className={styles.priceRow}>
                  <span className={styles.currency}>R$</span>
                  <span className={styles.priceAmount}>
                    {Math.floor(Number(cycleItem.monthly_equivalent))}
                  </span>
                  <span className={styles.priceInterval}>/mês</span>
                </div>

                <div className={styles.billingDetail}>
                  {cycleItem.cycle === "MONTHLY" && `Cobrado ${formatBRL(money(cycleItem.total_amount))} todo mês`}
                  {cycleItem.cycle === "QUARTERLY" && `Cobrado ${formatBRL(money(cycleItem.total_amount))} a cada 3 meses`}
                  {cycleItem.cycle === "YEARLY" && `Cobrado ${formatBRL(money(cycleItem.total_amount))} por ano`}
                </div>

                {hasDiscount && (
                  <div className={styles.savingsPill}>
                    Economize {formatPercentRounded(cycleItem.savings_percentage)}
                  </div>
                )}
              </div>

              <div className={styles.radioIndicator}>
                <input
                  type="radio"
                  name="billingCycle"
                  checked={isSelected}
                  onChange={() => handleSelectCycle(cycleItem.cycle)}
                  aria-label={`Selecionar plano ${meta?.name}`}
                />
                <span>{isSelected ? "Selecionado" : "Selecionar"}</span>
              </div>
            </div>
          );
        })}
      </div>

      {/* B-02a: quem ainda não tem conta começa o teste sem cartão. O plano
          e o pagamento ficam para dentro do sistema, antes do fim do teste. */}
      {!user ? (
        <div className={styles.checkoutSection}>
          <h2 className={styles.sectionHeading}>Comece sem cartão</h2>
          <div className={styles.loginPromptBox}>
            <IconCheck width="20" height="20" className={styles.loginPromptIcon} />
            <div>
              <strong>{TRIAL_DAYS} dias grátis, sem pagamento agora.</strong> Crie sua conta em 1 minuto,
              sem cartão e sem CPF. Você escolhe o plano só se decidir continuar.
            </div>
          </div>
          <Link to="/cadastro" className={styles.submitBtn} style={{ textDecoration: "none" }}>
            <span>Criar conta e começar {TRIAL_DAYS} dias grátis</span>
            <IconArrowRight width="18" height="18" />
          </Link>
          <p style={{ textAlign: "center", fontSize: "0.9rem", marginTop: "1rem" }}>
            Já tem conta? <Link to="/login">Entrar</Link>
          </p>
        </div>
      ) : (
      <div className={styles.checkoutSection}>
        <h2 className={styles.sectionHeading}>Finalizar Assinatura</h2>

        <form onSubmit={handleCheckout}>
          {/* Escolha do Método */}
          <div className={styles.fieldGroup} style={{ marginBottom: "1.25rem" }}>
            <label className={styles.label}>Forma de Pagamento</label>
            <div className={styles.methodSelector}>
              <button
                type="button"
                className={`${styles.methodBtn} ${billingType === "CREDIT_CARD" ? styles.methodSelected : ""}`}
                onClick={() => setBillingType("CREDIT_CARD")}
              >
                <IconCreditCard width="20" height="20" />
                <span>Cartão de Crédito</span>
              </button>
              <button
                type="button"
                className={`${styles.methodBtn} ${billingType === "PIX" ? styles.methodSelected : ""}`}
                onClick={() => setBillingType("PIX")}
              >
                <IconSparkles width="20" height="20" />
                <span>Pix</span>
              </button>
              <button
                type="button"
                className={`${styles.methodBtn} ${billingType === "BOLETO" ? styles.methodSelected : ""}`}
                onClick={() => setBillingType("BOLETO")}
              >
                <IconLock width="20" height="20" />
                <span>Boleto Bancário</span>
              </button>
            </div>
          </div>

          {/* Dados Fiscais para Nota */}
          <div className={styles.formGrid}>
            <div className={styles.fieldGroup}>
              <label className={styles.label} htmlFor="cpf-cnpj">
                CPF ou CNPJ (exigido pelo meio de pagamento)
              </label>
              <input
                id="cpf-cnpj"
                type="text"
                className={styles.input}
                placeholder="000.000.000-00"
                value={document}
                onChange={(e) => setDocument(e.target.value)}
              />
            </div>
            <div className={styles.fieldGroup}>
              <label className={styles.label} htmlFor="phone">
                WhatsApp / Telefone
              </label>
              <input
                id="phone"
                type="tel"
                className={styles.input}
                placeholder="(00) 00000-0000"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
              />
            </div>
          </div>

          {/* Cupom de Desconto */}
          <div style={{ marginBottom: "1.5rem" }}>
            <label className={styles.label}>Cupom de Inauguração ou Parceiro</label>
            <CouponInput
              selectedCycle={selectedCycle}
              appliedCoupon={appliedCoupon}
              onCouponApplied={setAppliedCoupon}
            />
          </div>

          {/* Resumo Financeiro */}
          <div className={styles.summaryBox}>
            <div className={styles.summaryRow}>
              <span>Plano Lumina Pro ({CYCLE_DETAILS[selectedCycle]?.name})</span>
              <span>{formatBRL(baseTotal)}</span>
            </div>

            {appliedCoupon && (
              <div className={styles.summaryRow} style={{ color: "#2e4d3f" }}>
                <span>Desconto Cupom ({appliedCoupon.code})</span>
                <span>- {formatBRL(discountAmount)}</span>
              </div>
            )}
            {appliedCoupon && couponDurationNote(appliedCoupon) && (
              <p className={styles.summaryNote}>{couponDurationNote(appliedCoupon)}</p>
            )}

            {chargeInfo?.trialRunning && (
              <div className={styles.summaryRow}>
                <span>Dias grátis restantes</span>
                <span style={{ color: "#2e4d3f", fontWeight: 600 }}>
                  {chargeInfo.daysLeft === 0
                    ? "último dia"
                    : `${chargeInfo.daysLeft} ${chargeInfo.daysLeft === 1 ? "dia" : "dias"}`}
                </span>
              </div>
            )}

            {chargeInfo && (
              <>
                <div className={styles.summaryTotal}>
                  <span>{chargeInfo.trialRunning ? "Você paga hoje:" : "Primeira cobrança:"}</span>
                  <span>{formatBRL(chargeInfo.trialRunning ? ZERO : finalTotal)}</span>
                </div>
                <p className={styles.summaryNote}>
                  {chargeInfo.trialRunning
                    ? `Primeira cobrança de ${formatBRL(finalTotal)} em ${formatDayMonth(chargeInfo.firstCharge)}.`
                    : `Vence em ${formatDayMonth(chargeInfo.firstCharge)}.`}{" "}
                  Depois, {renewalPhrase[selectedCycle]}.
                </p>
              </>
            )}
          </div>

          {checkoutError && (
            <div style={{ marginBottom: "1rem" }}>
              <p style={{ color: "#b4473c", fontSize: "0.875rem", margin: "0 0 0.5rem" }}>
                {checkoutError}
              </p>
            </div>
          )}

          <button
            type="submit"
            className={styles.submitBtn}
            disabled={isSubmitting}
          >
            {isSubmitting ? (
              <span>Processando no Asaas...</span>
            ) : (
              <>
                <span>
                  {"Continuar para o pagamento" +
                    (chargeInfo?.trialRunning ? " (sem cobrança hoje)" : "")}
                </span>
                <IconArrowRight width="18" height="18" />
              </>
            )}
          </button>

          <div className={styles.securityNote}>
            <IconLock width="14" height="14" />
            <span>Processamento seguro via Asaas Pagamentos • Cancele quando quiser</span>
          </div>
        </form>
      </div>
      )}

      {/* Lista de Recursos Incluídos */}
      <div className={styles.featuresGrid}>
        <h2 className={styles.featuresTitle}>Tudo o que sua clínica precisa em um só lugar</h2>
        <ul className={styles.featuresList}>
          {plan.features.map((feature, idx) => (
            <li key={idx} className={styles.featureItem}>
              <span className={styles.checkIcon}>
                <IconCheck width="18" height="18" />
              </span>
              <span>{feature}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
