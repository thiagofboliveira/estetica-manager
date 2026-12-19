import { Component, Suspense } from "react";
import type { ErrorInfo, ReactNode } from "react";
import { Outlet } from "react-router-dom";

import { isStaleBuildError, reloadOnceForNewVersion } from "@/lib/app/staleBuild";
import { Logger } from "@/lib/telemetry/logger";

interface Props {
  // G-08a: usado como elemento de rota (sem children explícito) — o
  // fallback de renderização usa <Outlet /> nesse caso. Continua
  // aceitando children explícito para quem quiser envolver uma árvore
  // fora do router (nenhum uso assim hoje, mas não quebra retrocompat).
  children?: ReactNode;
}

interface State {
  hasError: boolean;
  error?: Error;
}

export class GlobalErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    // Versão antiga aberta depois de um deploy: recarrega e some sozinho.
    if (isStaleBuildError(error) && reloadOnceForNewVersion()) return;
    Logger.captureException(error, { extra: errorInfo });
  }

  private handleReset = () => {
    this.setState({ hasError: false, error: undefined });
    window.location.href = "/";
  };

  public render() {
    if (this.state.hasError) {
      return (
        <div className="page" style={{ justifyContent: 'center', alignItems: 'center', minHeight: '100vh', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <h2>Ops! Algo deu errado.</h2>
          <p className="page__subtitle">
            {isStaleBuildError(this.state.error)
              ? "Saiu uma versão nova do Lumina. Recarregue a página para continuar."
              : "Ocorreu um erro inesperado ao abrir esta página."}
          </p>
          <button type="button" onClick={this.handleReset} className="button tap-target">
            Voltar ao Início
          </button>
        </div>
      );
    }

    return (
      <Suspense fallback={<p role="status" style={{ padding: 24 }}>Carregando…</p>}>
        {this.props.children ?? <Outlet />}
      </Suspense>
    );
  }
}
