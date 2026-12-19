import { type FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { TRIAL_DAYS } from "@/features/billing/trial";
import { api, ApiError } from "@/lib/http/client";
import { IconCheck, IconAlertTriangle } from "@/ui/icons";
import { LuminaMark } from "@/features/landing/LuminaMark";
import styles from "./LoginPage.module.css";
import { getAttribution } from "@/lib/telemetry/attribution";

type SignupResponse = { status: "invite_sent"; email: string };

/**
 * B-02a: cadastro público com teste grátis, sem cartão e sem senha aqui.
 * O backend cria a clínica e o Supabase manda um convite: a pessoa define
 * a senha pelo link (mesmo fluxo de /redefinir-senha do convite do admin).
 * A configuração da clínica fica no onboarding, não neste formulário.
 */
export function SignupPage() {
  const [name, setName] = useState("");
  const [clinicName, setClinicName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [accepted, setAccepted] = useState(false);
  const [isPending, setIsPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (isPending) return;
    setError(null);
    if (!accepted) {
      setError("Para continuar, aceite os Termos de Uso e a Política de Privacidade.");
      return;
    }
    setIsPending(true);
    try {
      const res = await api.post<SignupResponse>(
        "/public/signup",
        {
          name,
          clinic_name: clinicName,
          email,
          phone,
          accepted_terms: true,
          attribution: getAttribution(),
        },
        { public: true },
      );
      setSentTo(res.email);
    } catch (err) {
      if (err instanceof ApiError && err.status === 422) {
        setError("Confira os campos: nome, nome da clínica, e-mail e WhatsApp com DDD.");
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Não conseguimos criar sua conta agora. Tente de novo.");
      }
    } finally {
      setIsPending(false);
    }
  }

  return (
    <div className={styles.loginContainer}>
      <div className={styles.loginCardWrapper}>
        <div className={styles.brandSide}>
          <div className={styles.brandHeader}>
            <div className={styles.logoBadge}>
              <LuminaMark ink="#F7F4EE" gold="#E2C48E" />
            </div>
            <span className={styles.brandName}>Lumina Manager</span>
          </div>

          <div className={styles.brandBody}>
            <h2>Teste o Lumina por {TRIAL_DAYS} dias, de graça.</h2>
            <p>Sem cartão e sem CPF. Você escolhe o plano só se decidir continuar.</p>

            <div className={styles.featureHighlights}>
              <div className={styles.featureItem}>
                <span className={styles.featureDot}>
                  <IconCheck width="14" height="14" />
                </span>
                <span>Quem chamar hoje, com mensagem pronta no WhatsApp</span>
              </div>
              <div className={styles.featureItem}>
                <span className={styles.featureDot}>
                  <IconCheck width="14" height="14" />
                </span>
                <span>Lucro real de cada atendimento</span>
              </div>
              <div className={styles.featureItem}>
                <span className={styles.featureDot}>
                  <IconCheck width="14" height="14" />
                </span>
                <span>Agenda online no link da bio</span>
              </div>
            </div>
          </div>

          <div className={styles.brandFooter}>
            <Link to="/" className={styles.backLink}>
              ← Voltar para o início
            </Link>
          </div>
        </div>

        <div className={styles.formSide}>
          <div className={styles.formHeader}>
            <div>
                <h3>{sentTo ? "Confira seu e-mail" : "Crie sua conta"}</h3>
                <p>{sentTo ? "Falta só um passo" : "Leva menos de um minuto."}</p>
              </div>
          </div>

          {!sentTo && (
            <div className={styles.chips}>
              <span className={styles.chip}>{TRIAL_DAYS} dias grátis</span>
              <span className={styles.chip}>Sem cartão</span>
            </div>
          )}

          {sentTo ? (
            <div className={styles.devBox}>
              <div className={styles.devCardInfo}>
                <div className={styles.devCardHeader}>
                  <IconCheck width="16" height="16" />
                  <strong>Enviamos um link para {sentTo}</strong>
                </div>
                <p>
                  Abra o e-mail e clique no link para criar sua senha. Depois disso você já entra
                  no sistema, com o teste grátis ativo. Não chegou? Confira o spam.
                </p>
                <p>
                  Se este e-mail já tinha conta, é só <Link to="/login">entrar</Link> com a sua
                  senha.
                </p>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className={styles.form}>
              {error && (
                <div role="alert" className={styles.alertError}>
                  <IconAlertTriangle width="18" height="18" />
                  <span>{error}</span>
                </div>
              )}

              <div className={styles.inputGroup}>
                <label htmlFor="signup-name">Seu nome</label>
                <input
                  id="signup-name"
                  type="text"
                  autoComplete="name"
                  placeholder="Ana Souza"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  minLength={2}
                  required
                />
              </div>

              <div className={styles.inputGroup}>
                <label htmlFor="signup-clinic">Nome do seu espaço</label>
                <input
                  id="signup-clinic"
                  type="text"
                  autoComplete="organization"
                  placeholder="Estética Ana Souza"
                  value={clinicName}
                  onChange={(e) => setClinicName(e.target.value)}
                  minLength={2}
                  required
                />
              </div>

              <div className={styles.inputGroup}>
                <label htmlFor="signup-email">E-mail</label>
                <input
                  id="signup-email"
                  type="email"
                  inputMode="email"
                  autoComplete="email"
                  placeholder="voce@email.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>

              <div className={styles.inputGroup}>
                <label htmlFor="signup-phone">WhatsApp</label>
                <input
                  id="signup-phone"
                  type="tel"
                  inputMode="tel"
                  autoComplete="tel"
                  placeholder="(31) 98765-4321"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  required
                />
                <p className={styles.fieldHint}>Com DDD. Usamos só para ajudar você a começar.</p>
              </div>

              <label className={styles.checkboxRow}>
                <input
                  type="checkbox"
                  checked={accepted}
                  onChange={(e) => setAccepted(e.target.checked)}
                  required
                />
                <span>
                  Li e aceito os{" "}
                  <Link to="/termos" target="_blank" rel="noopener noreferrer">
                    Termos de Uso
                  </Link>{" "}
                  e a{" "}
                  <Link to="/privacidade" target="_blank" rel="noopener noreferrer">
                    Política de Privacidade
                  </Link>
                  .
                </span>
              </label>

              <button type="submit" disabled={isPending} className={styles.submitBtn}>
                {isPending ? "Criando sua conta…" : `Começar ${TRIAL_DAYS} dias grátis`}
              </button>

              <p className={styles.signupPrompt}>
                Já tem conta? <Link to="/login">Entrar</Link>
              </p>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
