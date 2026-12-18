import { type FormEvent, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { devLogin, getSessionToken } from "@/lib/auth/session";
import { useAuth } from "@/lib/auth/AuthContext";
import { IconSparkles, IconCheck, IconShield, IconAlertTriangle } from "@/ui/icons";
import { ThemeToggle } from "@/ui/ThemeToggle";
import { TRIAL_DAYS } from "@/features/billing/trial";
import styles from "./LoginPage.module.css";

const DEV_AUTH = import.meta.env.VITE_DEV_AUTH === "true";

export function LoginPage() {
  const navigate = useNavigate();
  const { user, isLoading, checkAuth } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isPending, setIsPending] = useState(false);
  const [authMode, setAuthMode] = useState<"dev" | "standard">(DEV_AUTH ? "dev" : "standard");
  const [showForgotPassword, setShowForgotPassword] = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotStatus, setForgotStatus] = useState<"idle" | "pending" | "sent" | "error">(
    "idle",
  );

  useEffect(() => {
    if (!isLoading && user) {
      const returnTo =
        sessionStorage.getItem("returnTo") ??
        (user.role === "superadmin" ? "/super-admin" : "/dashboard");
      sessionStorage.removeItem("returnTo");
      navigate(returnTo, { replace: true });
    }
  }, [user, isLoading, navigate]);

  async function goToReturnTo() {
    await checkAuth();
    const returnTo =
      sessionStorage.getItem("returnTo") ??
      (user?.role === "superadmin" ? "/super-admin" : "/dashboard");
    sessionStorage.removeItem("returnTo");
    navigate(returnTo, { replace: true });
  }

  const hasStoredToken =
    typeof window !== "undefined" &&
    (Boolean(localStorage.getItem("estetica.auth")) ||
      Boolean(sessionStorage.getItem("estetica.dev-auth.token")));

  if (user || (isLoading && hasStoredToken)) {
    return null;
  }

  async function handleDevLogin(e?: FormEvent) {
    if (e) e.preventDefault();
    setError(null);
    setIsPending(true);
    try {
      const token = await getSessionToken();
      setIsPending(false);
      if (!token) {
        setError("Não foi possível autenticar. Tente novamente.");
        return;
      }
      await goToReturnTo();
    } catch (err: unknown) {
      setIsPending(false);
      const errMsg = err instanceof Error ? err.message : "Erro ao conectar com servidor local.";
      setError(errMsg);
    }
  }

  async function handleForgotPasswordSubmit(e: FormEvent) {
    e.preventDefault();
    setForgotStatus("pending");
    try {
      const { supabase } = await import("@/lib/auth/supabase");
      // B-05: sem service_role — resetPasswordForEmail é uma chamada
      // pública do client (mesma anon key), o Supabase manda o e-mail.
      // Não revelamos se o e-mail existe ou não (mesma mensagem nos dois
      // casos) — evita enumerar contas cadastradas.
      await supabase.auth.resetPasswordForEmail(forgotEmail, {
        redirectTo: `${window.location.origin}/redefinir-senha`,
      });
      setForgotStatus("sent");
    } catch {
      setForgotStatus("error");
    }
  }

  async function handleStandardSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setIsPending(true);
    try {
      if (DEV_AUTH) {
        const token = await devLogin(email, password);
        setIsPending(false);
        if (!token) {
          setError("Não foi possível autenticar. Verifique se o e-mail está cadastrado.");
          return;
        }
        await goToReturnTo();
        return;
      }

      const { supabase } = await import("@/lib/auth/supabase");
      const { error: signInError } = await supabase.auth.signInWithPassword({
        email,
        password,
      });
      setIsPending(false);
      if (signInError) {
        setError("E-mail ou senha inválidos.");
        return;
      }
      await goToReturnTo();
    } catch {
      setIsPending(false);
      setError("Falha ao autenticar. Tente novamente.");
    }
  }

  return (
    <div className={styles.loginContainer}>
      <div className={styles.loginCardWrapper}>
        {/* Left Side: Brand & Value Prop */}
        <div className={styles.brandSide}>
          <div className={styles.brandHeader}>
            <div className={styles.logoBadge}>
              <IconSparkles width="20" height="20" />
            </div>
            <span className={styles.brandName}>Lumina</span>
          </div>

          <div className={styles.brandBody}>
            <h2>Gestão e inteligência de retorno para estética avançada.</h2>
            <p>
              Acesse o painel para orquestrar a régua de retenção via WhatsApp, controlar
              pacotes e blindar seu lucro real.
            </p>

            <div className={styles.featureHighlights}>
              <div className={styles.featureItem}>
                <span className={styles.featureDot}>
                  <IconCheck width="14" height="14" />
                </span>
                <span>Régua diária de WhatsApp com 1 toque</span>
              </div>
              <div className={styles.featureItem}>
                <span className={styles.featureDot}>
                  <IconCheck width="14" height="14" />
                </span>
                <span>Lucro real vs. provisório por sessão</span>
              </div>
              <div className={styles.featureItem}>
                <span className={styles.featureDot}>
                  <IconCheck width="14" height="14" />
                </span>
                <span>Agenda integrada à baixa de procedimentos</span>
              </div>
            </div>
          </div>

          <div className={styles.brandFooter}>
            <Link to="/" className={styles.backLink}>
              ← Voltar para o início
            </Link>
          </div>
        </div>

        {/* Right Side: Login Form */}
        <div className={styles.formSide}>
          <div className={styles.formHeader}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div>
                <h3>Acesse sua conta</h3>
                <p>Selecione a modalidade de acesso</p>
              </div>
              <ThemeToggle />
            </div>
          </div>

          {/* Quick Tab Switcher */}
          <div className={styles.tabSwitcher}>
            <button
              type="button"
              className={authMode === "standard" ? `${styles.tabBtn} ${styles.tabBtnActive}` : styles.tabBtn}
              onClick={() => setAuthMode("standard")}
            >
              Email & Senha
            </button>
            <button
              type="button"
              className={authMode === "dev" ? `${styles.tabBtn} ${styles.tabBtnActive}` : styles.tabBtn}
              onClick={() => setAuthMode("dev")}
            >
              Acesso Rápido Dev
            </button>
          </div>

          {error && (
            <div role="alert" className={styles.alertError}>
              <IconAlertTriangle width="18" height="18" />
              <span>{error}</span>
            </div>
          )}

          {authMode === "standard" && showForgotPassword ? (
            forgotStatus === "sent" ? (
              <div className={styles.devBox}>
                <div className={styles.devCardInfo}>
                  <div className={styles.devCardHeader}>
                    <IconCheck width="16" height="16" />
                    <strong>Verifique seu e-mail</strong>
                  </div>
                  <p>
                    Se <strong>{forgotEmail}</strong> estiver cadastrado, enviamos um link para
                    redefinir a senha. Confira também a caixa de spam.
                  </p>
                </div>
                <button
                  type="button"
                  className={styles.devSubmitBtn}
                  onClick={() => {
                    setShowForgotPassword(false);
                    setForgotStatus("idle");
                  }}
                >
                  Voltar para o login
                </button>
              </div>
            ) : (
              <form onSubmit={handleForgotPasswordSubmit} className={styles.form}>
                <div className={styles.inputGroup}>
                  <label htmlFor="forgot-email">Digite seu e-mail de acesso</label>
                  <input
                    id="forgot-email"
                    type="email"
                    inputMode="email"
                    autoComplete="email"
                    placeholder="doutora@clinica.com.br"
                    value={forgotEmail}
                    onChange={(e) => setForgotEmail(e.target.value)}
                    required
                  />
                </div>

                {forgotStatus === "error" && (
                  <div role="alert" className={styles.alertError}>
                    <IconAlertTriangle width="18" height="18" />
                    <span>Não foi possível enviar o link agora. Tente novamente.</span>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={forgotStatus === "pending"}
                  className={styles.submitBtn}
                >
                  {forgotStatus === "pending" ? "Enviando…" : "Enviar link de recuperação"}
                </button>

                <button
                  type="button"
                  className={styles.forgotLink}
                  onClick={() => setShowForgotPassword(false)}
                >
                  ← Voltar para o login
                </button>
              </form>
            )
          ) : authMode === "standard" ? (
            <form onSubmit={handleStandardSubmit} className={styles.form}>
              <div className={styles.inputGroup}>
                <label htmlFor="email">E-mail de Acesso</label>
                <input
                  id="email"
                  type="email"
                  inputMode="email"
                  autoComplete="email"
                  placeholder="doutora@clinica.com.br"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>

              <div className={styles.inputGroup}>
                <div className={styles.labelRow}>
                  <label htmlFor="password">Senha</label>
                  <button
                    type="button"
                    className={styles.forgotLink}
                    onClick={() => setShowForgotPassword(true)}
                  >
                    Esqueceu a senha?
                  </button>
                </div>
                <input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>

              <button
                type="submit"
                disabled={isPending}
                className={styles.submitBtn}
              >
                {isPending ? "Autenticando…" : "Entrar no Sistema"}
              </button>
            </form>
          ) : (
            <div className={styles.devBox}>
              <div className={styles.devCardInfo}>
                <div className={styles.devCardHeader}>
                  <IconShield width="16" height="16" />
                  <strong>Ambiente de Desenvolvimento</strong>
                </div>
                <p>
                  Autentica instantaneamente contra a API local (<code>/dev/login</code>)
                  com credenciais locais de teste.
                </p>
              </div>

              <button
                type="button"
                onClick={() => handleDevLogin()}
                disabled={isPending}
                className={styles.devSubmitBtn}
              >
                {isPending ? "Conectando ao Backend…" : "Entrar com Conta de Teste"}
              </button>
            </div>
          )}

          <p className={styles.signupPrompt}>
            Ainda não tem conta? <Link to="/cadastro">Teste grátis por {TRIAL_DAYS} dias</Link>
          </p>

          <div className={styles.termsNote}>
            Ao acessar, você concorda com nossos{" "}
            <Link to="/termos" target="_blank" rel="noopener noreferrer">
              Termos de Uso
            </Link>{" "}
            e nossa{" "}
            <Link to="/privacidade" target="_blank" rel="noopener noreferrer">
              Política de Privacidade (LGPD)
            </Link>
            .
          </div>
        </div>
      </div>
    </div>
  );
}
