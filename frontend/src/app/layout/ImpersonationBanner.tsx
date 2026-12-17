import { useNavigate } from "react-router-dom";
import { stopImpersonation, getImpersonationState } from "@/lib/auth/impersonation";
import { useAuth } from "@/lib/auth/AuthContext";
import styles from "./ImpersonationBanner.module.css";
import { IconEye } from "@/ui/icons";

export function ImpersonationBanner() {
  const state = getImpersonationState();
  const { checkAuth } = useAuth();
  const navigate = useNavigate();

  // Impersonar a própria conta (ver a clínica como gerente, sem trocar de
  // identidade) não precisa do aviso — não há confusão de "de quem são
  // esses dados", é o mesmo super-admin o tempo todo.
  if (!state.isImpersonating || state.isSelfImpersonation) return null;

  async function handleExit() {
    stopImpersonation();
    await checkAuth();
    navigate("/super-admin/clinicas", { replace: true });
  }

  return (
    <div className={styles.banner}>
      <span className={styles.icon}><IconEye width="16" height="16" /></span>
      <span className={styles.text}>
        Você está visualizando como{" "}
        <strong>{state.targetUserName ?? "Usuário"}</strong>
        {state.originalUserName && (
          <span className={styles.subtle}> · logado como {state.originalUserName}</span>
        )}
      </span>
      <button className={styles.exitBtn} onClick={handleExit}>
        ✕ Sair da visão
      </button>
    </div>
  );
}
