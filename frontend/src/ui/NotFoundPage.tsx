import { Link } from "react-router-dom";

/** Rota inexistente: avisa e oferece caminho, em vez de redirecionar em silêncio para o Início. */
export function NotFoundPage() {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "12px", padding: "32px 0", maxWidth: 520 }}>
      <h1 style={{ margin: 0 }}>Página não encontrada</h1>
      <p style={{ margin: 0, color: "var(--text-muted)" }}>
        O endereço que você abriu não existe ou foi movido. Volte para o início ou vá direto para a agenda.
      </p>
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
        <Link to="/dashboard" className="button tap-target">
          Ir para o início
        </Link>
        <Link to="/agenda" className="button button--secondary tap-target">
          Abrir a agenda
        </Link>
      </div>
    </div>
  );
}
