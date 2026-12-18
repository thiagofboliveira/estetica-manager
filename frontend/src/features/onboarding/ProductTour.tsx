import { useCallback, useEffect, useLayoutEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/lib/auth/AuthContext";
import { getImpersonationState } from "@/lib/auth/impersonation";
import { CURRENT_TERMS_VERSION } from "@/features/legal/TermsAcceptanceModal";
import {
  START_TOUR_EVENT,
  TOUR_STEPS,
  cardPlacement,
  findTarget,
  setTourStatus,
  tourStatus,
} from "./tour";
import styles from "./ProductTour.module.css";

type Phase = "idle" | "ask" | "touring";

/**
 * Tour do primeiro acesso. Pergunta uma vez (por usuária, neste aparelho) se ela
 * quer o tour de 1 minuto; dá para rever pelo menu, em "Ver tutorial".
 * A pergunta automática não aparece para a conta da plataforma, durante "Entrar
 * como" nem antes do aceite dos termos; "Ver tutorial" funciona para todas.
 */
export function ProductTour() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [phase, setPhase] = useState<Phase>("idle");
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const [targetKey, setTargetKey] = useState<string | null>(null);

  const eligible =
    !!user &&
    user.role !== "superadmin" &&
    !getImpersonationState().isImpersonating &&
    !!user.terms_accepted &&
    user.terms_version === CURRENT_TERMS_VERSION;

  // Primeira vez no Início: pergunta (com uma pausa para a tela carregar).
  useEffect(() => {
    if (!eligible || !user || phase !== "idle" || pathname !== "/dashboard") return;
    if (tourStatus(user.id) !== null) return;
    const t = window.setTimeout(() => setPhase("ask"), 900);
    return () => window.clearTimeout(t);
  }, [eligible, user, phase, pathname]);

  // "Ver tutorial" no menu: pedido explícito vale para qualquer conta logada
  // (a regra de quem vê a pergunta automática não pode deixar o botão morto).
  useEffect(() => {
    const start = () => {
      if (!user) return;
      navigate("/dashboard");
      setIndex(0);
      setPhase("touring");
    };
    window.addEventListener(START_TOUR_EVENT, start);
    return () => window.removeEventListener(START_TOUR_EVENT, start);
  }, [user, navigate]);

  const step = TOUR_STEPS[index];

  // Acha o destaque do passo. O Início carrega dados: tenta por ~1,5 s.
  const locate = useCallback(() => {
    const found = findTarget(step, document, window.innerWidth);
    setTargetKey(found?.key ?? null);
    setRect(found ? found.el.getBoundingClientRect() : null);
    return found;
  }, [step]);

  useLayoutEffect(() => {
    if (phase !== "touring") return;
    let tries = 0;
    let timer = 0;
    const attempt = () => {
      const found = locate();
      if (found) {
        found.el.scrollIntoView?.({ block: "center", behavior: "smooth" });
        window.setTimeout(locate, 350);
      } else if (tries++ < 6) {
        timer = window.setTimeout(attempt, 250);
      }
    };
    attempt();
    const onMove = () => locate();
    window.addEventListener("resize", onMove);
    window.addEventListener("scroll", onMove, true);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("resize", onMove);
      window.removeEventListener("scroll", onMove, true);
    };
  }, [phase, locate]);

  const finish = useCallback(
    (status: "done" | "skipped") => {
      if (user) setTourStatus(user.id, status);
      setPhase("idle");
      setIndex(0);
      setRect(null);
    },
    [user],
  );

  useEffect(() => {
    if (phase === "idle") return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && finish("skipped");
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [phase, finish]);

  if (phase === "idle") return null;

  if (phase === "ask") {
    return (
      <div className={styles.backdrop}>
        <div className={`${styles.card} ${styles.center}`} role="dialog" aria-modal="true" aria-label="Tutorial">
          <h2 className={styles.title}>Quer um tour de 1 minuto?</h2>
          <p className={styles.text}>
            Mostro onde fica o que você vai usar no dia a dia: lucro, atendimentos, agenda e retornos.
          </p>
          <div className={styles.actions}>
            <button type="button" className={styles.secondary} onClick={() => finish("skipped")}>
              Agora não
            </button>
            <button
              type="button"
              className={styles.primary}
              onClick={() => {
                setIndex(0);
                setPhase("touring");
              }}
              autoFocus
            >
              Ver o tour
            </button>
          </div>
          <p className={styles.hint}>Dá para ver depois no menu, em “Ver tutorial”.</p>
        </div>
      </div>
    );
  }

  const last = index === TOUR_STEPS.length - 1;
  const variant = targetKey ? step.textByTarget?.[targetKey] : undefined;
  const text = variant?.text ?? step.text;
  const title = variant?.title ?? step.title;
  const placement = cardPlacement(rect, window.innerHeight);
  const pad = 6;

  return (
    <div className={styles.layer}>
      {rect ? (
        <div
          className={styles.spotlight}
          style={{
            top: rect.top - pad,
            left: rect.left - pad,
            width: rect.width + pad * 2,
            height: rect.height + pad * 2,
          }}
          aria-hidden
        />
      ) : (
        <div className={styles.dim} aria-hidden />
      )}
      <div
        className={`${styles.card} ${placement === "top" ? styles.top : styles.bottom}`}
        role="dialog"
        aria-modal="true"
        aria-label={`Tutorial, passo ${index + 1} de ${TOUR_STEPS.length}`}
      >
        <p className={styles.counter}>
          {index + 1} de {TOUR_STEPS.length}
        </p>
        <h2 className={styles.title}>{title}</h2>
        <p className={styles.text}>{text}</p>
        <div className={styles.actions}>
          <button type="button" className={styles.link} onClick={() => finish("skipped")}>
            Pular
          </button>
          <span className={styles.spacer} />
          {index > 0 && (
            <button type="button" className={styles.secondary} onClick={() => setIndex((i) => i - 1)}>
              Voltar
            </button>
          )}
          <button
            type="button"
            className={styles.primary}
            onClick={() => (last ? finish("done") : setIndex((i) => i + 1))}
          >
            {!last ? "Próximo" : targetKey === "checklist-done" ? "Entendi" : "Começar a configurar"}
          </button>
        </div>
      </div>
    </div>
  );
}
