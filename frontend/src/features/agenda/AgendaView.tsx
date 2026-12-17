import { useState } from "react";
import { toast } from "@/ui/ToastContext";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { formatLocalDate } from "@/lib/format/date";
import { useAuth } from "@/lib/auth/AuthContext";
import { ClinicScopeSelector, type ClinicScopeValue } from "@/features/clinic-management/ClinicScopeSelector";
import type { AgendaItem, SessionStatus } from "./api";
import { useAgenda, useScheduleSession, useUpdateBooking } from "./hooks";
import { saleNavStateForBooking, saleUrlForBooking } from "./saleLink";
import { RescheduleModal } from "./RescheduleModal";
import { VisualTimelineAgenda } from "./VisualTimelineAgenda";
import { NewBookingModal } from "./NewBookingModal";
import { confirmDialog } from "@/ui/confirmDialog";

type ViewMode = "all" | "today" | "week" | "month" | "custom";

// Grade do calendário mensal mostra semanas completas, então o range
// consultado precisa incluir os dias de padding do mês anterior/seguinte
// que aparecem na mesma semana do dia 1 e do último dia do mês.
function getMonthGridRange(reference: Date): { from: string; to: string } {
  const firstOfMonth = new Date(reference.getFullYear(), reference.getMonth(), 1);
  const lastOfMonth = new Date(reference.getFullYear(), reference.getMonth() + 1, 0);

  const gridStart = new Date(firstOfMonth);
  gridStart.setDate(gridStart.getDate() - gridStart.getDay());

  const gridEnd = new Date(lastOfMonth);
  gridEnd.setDate(gridEnd.getDate() + (6 - gridEnd.getDay()));

  return { from: formatLocalDate(gridStart), to: formatLocalDate(gridEnd) };
}

export function AgendaView() {
  const navigate = useNavigate();
  const scheduleSession = useScheduleSession();
  const updateBooking = useUpdateBooking();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin" || user?.role === "superadmin" || Boolean(user?.is_superuser);
  const [clinicScope, setClinicScope] = useState<ClinicScopeValue>(() => ({
    scope: isAdmin && user?.clinic_id ? "clinic" : "me",
  }));

  // A lista cronológica é a visão padrão: quem marca o horário costuma ser a cliente (página
  // pública), e a profissional quer ver "quem vem e quando", não montar a grade.
  // Por isso a agenda abre em "Todos os próximos": tudo de hoje em diante, sem escolher
  // semana ou mês. ?visao=grade abre na grade de horários dos próximos 7 dias.
  const [searchParams] = useSearchParams();
  const startInGrid = searchParams.get("visao") === "grade";
  const [mode, setMode] = useState<ViewMode>(() => (startInGrid ? "week" : "all"));
  const [slotToBook, setSlotToBook] = useState<string | null>(null);
  const [rescheduling, setRescheduling] = useState<AgendaItem | null>(null);
  const [monthCursor, setMonthCursor] = useState(() => new Date());

  const todayStr = formatLocalDate(new Date());
  // "7 dias" = hoje + 6: o intervalo inclui os dois extremos (hoje + 7 mostrava 8 dias).
  const next7Days = new Date();
  next7Days.setDate(next7Days.getDate() + 6);
  const next7DaysStr = formatLocalDate(next7Days);

  const [customFrom, setCustomFrom] = useState(todayStr);
  const [customTo, setCustomTo] = useState(next7DaysStr);

  const monthGridRange = getMonthGridRange(monthCursor);

  const dateFrom =
    mode === "all" || mode === "today" || mode === "week"
      ? todayStr
      : mode === "month"
        ? monthGridRange.from
        : customFrom;
  // Fim da faixa exibida (faixa de dias da grade). Em "Todos os próximos" a consulta não tem
  // fim (queryTo = null); a grade mostra os próximos 7 dias e navega além deles sem recarregar.
  const dateTo =
    mode === "today" ? todayStr : mode === "all" || mode === "week" ? next7DaysStr : mode === "month" ? monthGridRange.to : customTo;
  const queryTo: string | null = mode === "all" ? null : dateTo;

  // Dia em foco na grade. Vive aqui (e não no componente da grade, que remonta a cada nova
  // consulta). Fora da faixa carregada não há dados: a grade mostraria um dia vazio e ainda
  // ofereceria agendar no passado, então navegar para fora AMPLIA o período (N3 da revisão).
  const [pickedDate, setPickedDate] = useState<string | null>(null);
  const inRange = (d: string) => d >= dateFrom && (queryTo === null || d <= queryTo);
  const selectedDate =
    pickedDate && inRange(pickedDate) ? pickedDate : inRange(todayStr) ? todayStr : dateFrom;

  function handleSelectDate(d: string) {
    if (!inRange(d)) {
      setCustomFrom(d < dateFrom ? d : dateFrom);
      setCustomTo(d > dateTo ? d : dateTo);
      setMode("custom");
    }
    setPickedDate(d);
  }

  const query = useAgenda(dateFrom, queryTo, {
    scope: clinicScope.scope,
    professional_id: clinicScope.professional_id,
  });

  async function handleUpdateSessionStatus(session: AgendaItem, status: SessionStatus) {
    const statusLabel = status === "COMPLETED" ? "Concluída" : "Falta (No-show)";
    if (!await confirmDialog(`Deseja marcar esta sessão como ${statusLabel}?`)) {
      return;
    }
    try {
      await scheduleSession.mutateAsync({
        id: session.id,
        payload: { status },
      });
    } catch {
      toast.error("Não foi possível atualizar o status da sessão.");
    }
  }

  async function handleCancelItem(item: AgendaItem) {
    if (!(await confirmDialog(`Cancelar o atendimento de ${item.patient_name}? Ele sai da agenda.`))) {
      return;
    }
    try {
      if (item.type === "BOOKING") {
        await updateBooking.mutateAsync({ id: item.id, payload: { status: "CANCELLED" } });
      } else {
        await scheduleSession.mutateAsync({ id: item.id, payload: { status: "CANCELLED" } });
      }
      toast.success("Atendimento cancelado.");
    } catch {
      toast.error("Não foi possível cancelar o atendimento.");
    }
  }

  function handleConvertBooking(booking: AgendaItem) {
    navigate(saleUrlForBooking(booking), { state: saleNavStateForBooking(booking) });
  }

  return (
    <div className="agenda-view">
      <div className="agenda-view__controls" style={{ marginBottom: "18px", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
        <div className="tab-group" role="group" aria-label="Período da agenda">
          <button
            type="button"
            className="tab-button tap-target"
            aria-pressed={mode === "all"}
            onClick={() => setMode("all")}
          >
            Todos os próximos
          </button>
          <button
            type="button"
            className="tab-button tap-target"
            aria-pressed={mode === "today"}
            onClick={() => setMode("today")}
          >
            Hoje
          </button>
          <button
            type="button"
            className="tab-button tap-target"
            aria-pressed={mode === "week"}
            onClick={() => setMode("week")}
          >
            7 dias
          </button>
          <button
            type="button"
            className="tab-button tap-target"
            aria-pressed={mode === "month"}
            onClick={() => {
              setMonthCursor(new Date());
              setMode("month");
            }}
          >
            Mês
          </button>
          <button
            type="button"
            className="tab-button tap-target"
            aria-pressed={mode === "custom"}
            onClick={() => setMode("custom")}
          >
            Personalizado
          </button>
        </div>

        <ClinicScopeSelector
          value={clinicScope}
          onChange={setClinicScope}
        />

        {mode === "custom" && (
          <div className="form__row" style={{ marginTop: "12px" }}>
            <label className="form__field">
              <span>De</span>
              <input type="date" value={customFrom} onChange={(e) => setCustomFrom(e.target.value)} />
            </label>
            <label className="form__field">
              <span>Até</span>
              <input type="date" value={customTo} onChange={(e) => setCustomTo(e.target.value)} />
            </label>
          </div>
        )}
      </div>

      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando agenda visual…</p>}
        empty={null}
        isEmpty={() => false}
      >
        {(items) => (
          <VisualTimelineAgenda
            items={items}
            currentDateFrom={dateFrom}
            currentDateTo={dateTo}
            selectedDate={selectedDate}
            onSelectDate={handleSelectDate}
            defaultViewType={mode === "month" ? "month" : "timeline"}
            initialViewType={startInGrid ? "timeline" : "list"}
            listEmptyMessage={
              mode === "all"
                ? "Nenhum agendamento de hoje em diante."
                : "Nenhum agendamento encontrado no período."
            }
            monthCursor={mode === "month" ? monthCursor : undefined}
            onNavigateMonth={(delta) => {
              setMonthCursor((prev) => new Date(prev.getFullYear(), prev.getMonth() + delta, 1));
            }}
            onUpdateSessionStatus={handleUpdateSessionStatus}
            onConvertBooking={handleConvertBooking}
            onCancelItem={handleCancelItem}
            onRescheduleItem={setRescheduling}
            onBookSlot={(slotDateTimeISO) => setSlotToBook(slotDateTimeISO)}
            currentProfessionalId={user?.id}
          />
        )}
      </AsyncBoundary>

      {rescheduling && <RescheduleModal item={rescheduling} onClose={() => setRescheduling(null)} />}

      {slotToBook && (
        <NewBookingModal
          initialDateTime={slotToBook}
          onClose={() => setSlotToBook(null)}
        />
      )}
    </div>
  );
}
