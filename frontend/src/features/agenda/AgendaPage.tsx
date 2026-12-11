import { useState } from "react";
import { Link } from "react-router-dom";
import { AgendaView } from "./AgendaView";
import { OpenPackagesList } from "./OpenPackagesList";
import { NewBookingModal } from "./NewBookingModal";
import { NoShowAlert } from "./NoShowAlert";
import { AwaitingOutcomeAlert } from "./AwaitingOutcomeAlert";
import { PublicBookingBanner } from "./PublicBookingBanner";
import { ScheduleNotConfiguredBanner } from "./ScheduleNotConfiguredBanner";

type Tab = "agenda" | "packages";

export function AgendaPage() {
  const [tab, setTab] = useState<Tab>("agenda");
  const [showBookingModal, setShowBookingModal] = useState(false);

  return (
    <div className="page">
      <header className="page__header">
        <h1>Agenda & Atendimentos</h1>
        <button
          type="button"
          onClick={() => setShowBookingModal(true)}
          className="button tap-target"
        >
          + Novo agendamento
        </button>
        <Link to="/agenda/horarios" className="button button--ghost tap-target">
          Horários e folgas
        </Link>
      </header>

      <ScheduleNotConfiguredBanner />

      <PublicBookingBanner />

      <div className="tab-group" role="tablist" aria-label="Abas da agenda">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "agenda"}
          className="tab-button tap-target"
          onClick={() => setTab("agenda")}
        >
          Agenda do Dia / Semana
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "packages"}
          className="tab-button tap-target"
          onClick={() => setTab("packages")}
        >
          Pacotes com Saldo em Aberto
        </button>
      </div>

      <div className="tab-content">
        {tab === "agenda" && (
          <>
            <AwaitingOutcomeAlert />
            <NoShowAlert />
            <AgendaView />
          </>
        )}
        {tab === "packages" && <OpenPackagesList />}
      </div>

      {showBookingModal && (
        <NewBookingModal onClose={() => setShowBookingModal(false)} />
      )}
    </div>
  );
}
