import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import styles from "./LandingPage.module.css";
import { LuminaMark } from "./LuminaMark";
import { TRIAL_DAYS } from "@/features/billing/trial";
import {
  IconCalendar,
  IconCheck,
  IconClock,
  IconShield,
  IconTrendingUp,
  IconWhatsApp,
} from "@/ui/icons";
import { useAuth } from "@/lib/auth/AuthContext";

type PlanId = "mensal" | "trimestral" | "anual";

/** Preços de inauguração. Só exibição: strings prontas, nenhuma conta no cliente. */
const PLANS: Record<PlanId, { label: string; price: string; billing: string; badge?: string }> = {
  mensal: { label: "Mensal", price: "80", billing: "Cobrado R$ 80 por mês" },
  trimestral: {
    label: "Trimestral",
    price: "65",
    billing: "Cobrado R$ 195 a cada 3 meses",
    badge: "Economize 18%",
  },
  anual: {
    label: "Anual",
    price: "50",
    billing: "Cobrado R$ 600 por ano",
    badge: "Economize R$ 360",
  },
};
const PLAN_ORDER: PlanId[] = ["mensal", "trimestral", "anual"];

const FEATURES_INCLUDED = [
  "Retornos e aniversários do dia",
  "Agenda com link de agendamento na bio",
  "Controle de pacotes e sessões",
  "Lucro de verdade e despesas fixas",
  "Anamnese digital com assinatura",
  "Fotos de antes e depois",
  "Mensagens prontas para o WhatsApp",
];

const FAQ = [
  {
    q: "Posso usar só no celular?",
    a: "Sim. O Lumina foi desenhado primeiro para o celular e funciona também no computador.",
  },
  {
    q: "Preciso de cartão para testar?",
    a: `Não. São ${TRIAL_DAYS} dias completos sem cartão. Só pedimos pagamento se você decidir continuar.`,
  },
  {
    q: "Meus dados ficam seguros?",
    a: "Sim. Cada clínica vê apenas os próprios dados, e o envio de mensagens respeita o consentimento de contato de cada paciente (LGPD).",
  },
  {
    q: "Posso cancelar quando quiser?",
    a: "Pode. Não há taxa de adesão nem fidelidade.",
  },
];

/** Linhas do quadro de exemplo do hero. Nomes e procedimentos fictícios. */
const PREVIEW_ROWS = [
  { initials: "CS", name: "Camila S.", detail: "Toxina botulínica · venceu há 5 dias", tone: "sage" },
  { initials: "JR", name: "Juliana R.", detail: "Pacote limpeza · 3 de 6 sessões", tone: "gold" },
  { initials: "PM", name: "Patrícia M.", detail: "Aniversário amanhã", tone: "sage" },
] as const;

function Brand() {
  return (
    <Link to="/" className={styles.brand} aria-label="Lumina Manager, página inicial">
      <LuminaMark className={styles.brandMark} />
      <span className={styles.brandName}>Lumina</span>
      <span className={styles.brandSuffix}>Manager</span>
    </Link>
  );
}

export function LandingPage() {
  const { user, isLoading } = useAuth();
  const navigate = useNavigate();
  const [plan, setPlan] = useState<PlanId>("anual");

  useEffect(() => {
    if (!isLoading && user) {
      if (user.role === "superadmin") {
        navigate("/super-admin", { replace: true });
      } else {
        navigate("/dashboard", { replace: true });
      }
    }
  }, [user, isLoading, navigate]);

  // Se houver indício de token no storage e estiver checando auth, aguarda sem piscar a landing
  const hasStoredToken =
    typeof window !== "undefined" &&
    (Boolean(localStorage.getItem("estetica.auth")) ||
      Boolean(sessionStorage.getItem("estetica.dev-auth.token")));

  if (user || (isLoading && hasStoredToken)) {
    return null;
  }

  const current = PLANS[plan];
  const ctaLabel = `Testar ${TRIAL_DAYS} dias grátis`;

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div className={`${styles.wrap} ${styles.headerInner}`}>
          <Brand />
          <nav className={styles.nav} aria-label="Seções da página">
            <a href="#recursos">Recursos</a>
            <a href="#como-funciona">Como funciona</a>
            <a href="#planos">Planos</a>
            <a href="#duvidas">Dúvidas</a>
          </nav>
          <div className={styles.headerActions}>
            <Link to="/login" className={styles.linkEnter}>
              Entrar
            </Link>
            <Link to="/cadastro" className={styles.btnHeader}>
              <span className={styles.onlyMobile}>Testar grátis</span>
              <span className={styles.onlyDesktop}>{ctaLabel}</span>
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className={`${styles.wrap} ${styles.hero}`}>
          <div className={styles.heroText}>
            <p className={styles.eyebrow}>Para esteticistas e clínicas de estética</p>
            <h1 className={styles.heroTitle}>Agenda cheia, sem esquecer nenhuma paciente.</h1>
            <p className={styles.heroLead}>
              O Lumina avisa quem está na hora de voltar, organiza seus pacotes e mostra quanto
              sobra de verdade no fim do mês.
            </p>
            <div className={styles.heroCtas}>
              <Link to="/cadastro" className={styles.btnPrimary}>
                {ctaLabel}
              </Link>
              <a href="#como-funciona" className={styles.btnGhost}>
                Ver como funciona
              </a>
            </div>
            <p className={styles.heroNote}>
              Sem cartão de crédito · cancele quando quiser
            </p>
          </div>

          <div className={styles.heroVisual}>
            <figure className={styles.previewCard} aria-label="Exemplo da lista Quem chamar hoje">
              <div className={styles.previewHead}>
                <span className={styles.previewTitle}>Quem chamar hoje</span>
                <span className={styles.previewTag}>Exemplo</span>
              </div>
              <ul className={styles.previewList}>
                {PREVIEW_ROWS.map((row) => (
                  <li key={row.initials} className={styles.previewRow}>
                    <span
                      className={`${styles.avatar} ${row.tone === "gold" ? styles.avatarGold : ""}`}
                      aria-hidden="true"
                    >
                      {row.initials}
                    </span>
                    <span className={styles.previewInfo}>
                      <span className={styles.previewName}>{row.name}</span>
                      <span className={styles.previewDetail}>{row.detail}</span>
                    </span>
                    <span className={styles.previewAction} aria-hidden="true">
                      <IconWhatsApp width="18" height="18" />
                    </span>
                  </li>
                ))}
              </ul>
            </figure>
          </div>
        </section>

        {/* Faixa de credibilidade: só o que é verdade */}
        <section className={styles.proof}>
          <div className={`${styles.wrap} ${styles.proofInner}`}>
            <p className={styles.proofQuote}>
              “Criado junto com uma esteticista que usa o Lumina todos os dias no próprio espaço.”
            </p>
            <p className={styles.proofMeta}>Feito em Belo Horizonte · dados protegidos conforme a LGPD</p>
          </div>
        </section>

        {/* Problema */}
        <section className={`${styles.wrap} ${styles.section}`}>
          <p className={styles.eyebrow}>O problema</p>
          <h2 className={styles.h2}>A paciente não some. Ela só não foi lembrada.</h2>
          <ol className={styles.problems}>
            <li className={styles.problemCard}>
              <span className={styles.problemNum} aria-hidden="true">01</span>
              <div>
                <h3 className={styles.h3}>Retornos esquecidos</h3>
                <p className={styles.muted}>
                  Ninguém tem tempo de folhear fichas para saber quem precisa retocar.
                </p>
              </div>
            </li>
            <li className={styles.problemCard}>
              <span className={styles.problemNum} aria-hidden="true">02</span>
              <div>
                <h3 className={styles.h3}>Pacotes no caderno</h3>
                <p className={styles.muted}>
                  Quantas sessões ainda faltam? Ficam no papel ou na memória.
                </p>
              </div>
            </li>
            <li className={styles.problemCard}>
              <span className={styles.problemNum} aria-hidden="true">03</span>
              <div>
                <h3 className={styles.h3}>Dinheiro que parece sobra</h3>
                <p className={styles.muted}>
                  Pacote pago adiantado entra no caixa, mas as sessões ainda vão acontecer.
                </p>
              </div>
            </li>
          </ol>
        </section>

        {/* Recursos */}
        <section id="recursos" className={styles.band}>
          <div className={`${styles.wrap} ${styles.section}`}>
            <p className={styles.eyebrow}>O que o Lumina faz</p>
            <h2 className={styles.h2}>Tudo o que a sua rotina pede, e nada a mais.</h2>
            <div className={styles.features}>
              <article className={styles.feature}>
                <span className={styles.featureIcon} aria-hidden="true"><IconClock width="24" height="24" /></span>
                <div>
                  <h3 className={styles.h3}>Retornos na hora certa</h3>
                  <p className={styles.muted}>
                    Cada procedimento tem seu prazo de retorno. Todo dia aparece a lista de quem
                    chamar, com a mensagem pronta para o WhatsApp.
                  </p>
                </div>
              </article>
              <article className={styles.feature}>
                <span className={styles.featureIcon} aria-hidden="true"><IconCalendar width="24" height="24" /></span>
                <div>
                  <h3 className={styles.h3}>Agenda + link na bio</h3>
                  <p className={styles.muted}>
                    Suas pacientes marcam sozinhas pelo link do Instagram. Você só confirma.
                  </p>
                </div>
              </article>
              <article className={styles.feature}>
                <span className={styles.featureIcon} aria-hidden="true"><IconTrendingUp width="24" height="24" /></span>
                <div>
                  <h3 className={styles.h3}>Lucro de verdade</h3>
                  <p className={styles.muted}>
                    Pacote vendido conta como lucro conforme cada sessão é feita. Você sabe o que
                    já é seu e o que ainda é compromisso.{" "}
                    <Link to="/como-calculamos">Veja como calculamos</Link>.
                  </p>
                </div>
              </article>
              <article className={styles.feature}>
                <span className={styles.featureIcon} aria-hidden="true"><IconShield width="24" height="24" /></span>
                <div>
                  <h3 className={styles.h3}>Ficha, fotos e LGPD</h3>
                  <p className={styles.muted}>
                    Anamnese digital com assinatura, fotos de antes e depois e consentimento de
                    contato de cada paciente.
                  </p>
                </div>
              </article>
            </div>
          </div>
        </section>

        {/* Como funciona */}
        <section id="como-funciona" className={`${styles.wrap} ${styles.section}`}>
          <p className={styles.eyebrow}>Como começa</p>
          <h2 className={styles.h2}>Pronta para usar em uma tarde.</h2>
          <ol className={styles.steps}>
            <li className={styles.step}>
              <span className={styles.stepNum} aria-hidden="true">1</span>
              <div>
                <h3 className={styles.h3}>Cadastre seus procedimentos</h3>
                <p className={styles.muted}>Preço, duração e prazo de retorno.</p>
              </div>
            </li>
            <li className={styles.step}>
              <span className={styles.stepNum} aria-hidden="true">2</span>
              <div>
                <h3 className={styles.h3}>Coloque o link na bio</h3>
                <p className={styles.muted}>As pacientes já começam a agendar.</p>
              </div>
            </li>
            <li className={styles.step}>
              <span className={`${styles.stepNum} ${styles.stepNumSolid}`} aria-hidden="true">3</span>
              <div>
                <h3 className={styles.h3}>Abra a lista do dia</h3>
                <p className={styles.muted}>Chame quem está na hora de voltar.</p>
              </div>
            </li>
          </ol>
        </section>

        {/* Planos */}
        <section id="planos" className={styles.band}>
          <div className={`${styles.wrap} ${styles.section}`}>
            <div className={styles.pricingHead}>
              <p className={styles.eyebrow}>Preço de inauguração</p>
              <h2 className={styles.h2}>Um plano, com tudo incluso.</h2>
              <p className={styles.lead}>
                Escolha só como prefere pagar. Preço travado por 12 meses para as primeiras clínicas.
              </p>
            </div>

            {/* Mobile: seletor + um cartão */}
            <div className={styles.pricingMobile}>
              <div className={styles.segmented} role="radiogroup" aria-label="Forma de pagamento">
                {PLAN_ORDER.map((id) => (
                  <button
                    key={id}
                    type="button"
                    role="radio"
                    aria-checked={plan === id}
                    className={plan === id ? styles.segmentOn : styles.segment}
                    onClick={() => setPlan(id)}
                  >
                    {PLANS[id].label}
                  </button>
                ))}
              </div>
              <div className={styles.planCard}>
                <div className={styles.planTop}>
                  <span className={styles.planName}>Lumina Pro</span>
                  {current.badge && <span className={styles.badgeGold}>{current.badge}</span>}
                </div>
                <PriceRow price={current.price} />
                <p className={styles.planBilling}>{current.billing}</p>
                <hr className={styles.divider} />
                <FeatureList />
                <Link to="/cadastro" className={`${styles.btnPrimary} ${styles.btnBlock}`}>
                  Começar {TRIAL_DAYS} dias grátis
                </Link>
                <p className={styles.planFoot}>A primeira cobrança só acontece depois do teste.</p>
              </div>
            </div>

            {/* Desktop: três formas de pagar lado a lado */}
            <div className={styles.pricingDesktop}>
              <div className={styles.planGrid}>
                {PLAN_ORDER.map((id) => {
                  const p = PLANS[id];
                  const featured = id === "anual";
                  return (
                    <div key={id} className={featured ? styles.planColFeatured : styles.planCol}>
                      <div className={styles.planTop}>
                        <span className={styles.planName}>{p.label}</span>
                        {featured ? (
                          <span className={styles.badgeLight}>Maior economia</span>
                        ) : (
                          p.badge && <span className={styles.badgeGold}>{p.badge}</span>
                        )}
                      </div>
                      <PriceRow price={p.price} />
                      <p className={styles.planBilling}>
                        {p.billing}
                        {featured && p.badge ? ` · ${p.badge}` : ""}
                      </p>
                      <Link
                        to="/cadastro"
                        className={featured ? styles.btnLight : styles.btnOutline}
                      >
                        Começar grátis
                      </Link>
                    </div>
                  );
                })}
              </div>
              <ul className={styles.includedInline}>
                {FEATURES_INCLUDED.map((f) => (
                  <li key={f}>
                    <IconCheck width="16" height="16" aria-hidden="true" />
                    {f}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        {/* Dúvidas */}
        <section id="duvidas" className={`${styles.wrap} ${styles.section} ${styles.faqSection}`}>
          <div className={styles.faqIntro}>
            <h2 className={styles.h2}>Perguntas frequentes</h2>
            <p className={styles.muted}>Ainda com dúvida? Comece o teste e fale com a gente por lá.</p>
          </div>
          <div className={styles.faqList}>
            {FAQ.map((item, i) => (
              <details key={item.q} className={styles.faqItem} open={i === 0}>
                <summary className={styles.faqQ}>{item.q}</summary>
                <p className={styles.faqA}>{item.a}</p>
              </details>
            ))}
          </div>
        </section>

        {/* CTA final */}
        <section className={styles.wrap}>
          <div className={styles.finalCta}>
            <LuminaMark className={styles.finalMark} ink="#F7F4EE" gold="#E2C48E" />
            <h2 className={styles.finalTitle}>Comece hoje. A primeira lista sai amanhã cedo.</h2>
            <Link to="/cadastro" className={styles.btnLight}>
              {ctaLabel}
            </Link>
          </div>
        </section>
      </main>

      <footer className={styles.footer}>
        <div className={`${styles.wrap} ${styles.footerInner}`}>
          <div>
            <Brand />
            <p className={styles.footerTag}>Gestão para clínicas de estética</p>
          </div>
          <nav className={styles.footerLinks} aria-label="Rodapé">
            <Link to="/login">Entrar</Link>
            <Link to="/como-calculamos">Como calculamos</Link>
            <Link to="/termos">Termos de uso</Link>
            <Link to="/privacidade">Privacidade (LGPD)</Link>
          </nav>
        </div>
        <p className={`${styles.wrap} ${styles.copyright}`}>
          © {new Date().getFullYear()} Lumina Manager. Todos os direitos reservados.
        </p>
      </footer>
    </div>
  );
}

function PriceRow({ price }: { price: string }) {
  return (
    <p className={styles.priceRow}>
      <span className={styles.priceCur}>R$</span>
      <span className={styles.priceVal}>{price}</span>
      <span className={styles.pricePer}>/mês</span>
    </p>
  );
}

function FeatureList() {
  return (
    <ul className={styles.featureList}>
      {FEATURES_INCLUDED.map((f) => (
        <li key={f}>
          <IconCheck width="20" height="20" aria-hidden="true" />
          <span>{f}</span>
        </li>
      ))}
    </ul>
  );
}
