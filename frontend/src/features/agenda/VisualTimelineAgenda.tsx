import { useState, useMemo, useEffect } from "react";
import type { AgendaItem, SessionStatus } from "./api";
import { formatLocalDate } from "@/lib/format/date";
import { IconCalendar, IconCheck, IconPlus, IconSparkles, IconAlertTriangle, IconWhatsApp } from "@/ui/icons";
import { useConfirmSession } from "./hooks";
import { chargeLabel } from "./saleLink";
import { RiskAlertChip } from "./RiskAlertChip";
import {
  DEFAULT_GRID_STEP,
  GRID_STEPS,
  formatRowTime,
  gridHours,
  gridRows,
  isPastRow,
  type GridStep,
} from "./gridHours";
import { useWorkHours } from "@/features/schedule/hooks";
import { toast } from "@/ui/ToastContext";
import styles from "./VisualTimelineAgenda.module.css";

interface Props {
  items: AgendaItem[];
  currentDateFrom: string;
  currentDateTo: string;
  /** Dia em foco. Vive no pai: sobrevive a nova consulta e, ao sair da faixa carregada, o pai amplia o período. */
  selectedDate: string;
  onSelectDate: (dateStr: string) => void;
  defaultViewType?: "timeline" | "month";
  monthCursor?: Date;
  onNavigateMonth?: (delta: number) => void;
  onUpdateSessionStatus: (item: AgendaItem, status: SessionStatus) => void;
  onConvertBooking: (item: AgendaItem) => void;
  onCancelItem: (item: AgendaItem) => void;
  onRescheduleItem: (item: AgendaItem) => void;
  onBookSlot: (slotDateTimeISO: string) => void;
  /** Na visão da clínica a agenda traz itens de outras profissionais; a API só age no tenant do JWT (I2). */
  currentProfessionalId?: string;
}

const WEEKDAY_LABELS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];

export function VisualTimelineAgenda({
  items,
  currentDateFrom,
  currentDateTo,
  selectedDate,
  onSelectDate,
  defaultViewType,
  monthCursor,
  onNavigateMonth,
  onUpdateSessionStatus,
  onConvertBooking,
  onCancelItem,
  onRescheduleItem,
  onBookSlot,
  currentProfessionalId,
}: Props) {
  const isOwn = (item: AgendaItem) =>
    !item.professional_id || !currentProfessionalId || item.professional_id === currentProfessionalId;
  const [viewType, setViewType] = useState<"timeline" | "list" | "month">(defaultViewType ?? "timeline");
  const confirmMutation = useConfirmSession();

  const handleConfirmAttendance = async (item: AgendaItem) => {
    try {
      await confirmMutation.mutateAsync({
        session_id: item.id,
        type: item.type,
      });
      toast.success("Presença confirmada!");
    } catch {
      toast.show("Não foi possível confirmar a presença.", "error");
    }
  };

  // O controle externo (abas "Mês" / "Próximos 7 dias") define qual visão
  // faz sentido para o range consultado; sincroniza sem apagar a escolha
  // manual do usuário dentro do mesmo range (ex.: trocar para "Lista").
  useEffect(() => {
    if (defaultViewType) setViewType(defaultViewType);
  }, [defaultViewType, currentDateFrom, currentDateTo]);

  const todayStr = formatLocalDate(new Date());
  const setSelectedDate = onSelectDate;

  // Linhas da grade = expediente configurado (e toda hora que já tem atendimento).
  const workHoursQuery = useWorkHours();
  const dayHoursWithItems = useMemo(
    () => items.filter((it) => formatLocalDate(new Date(it.scheduled_at)) === selectedDate).map((it) => new Date(it.scheduled_at).getHours()),
    [items, selectedDate],
  );
  const operatingHours = useMemo(
    () => gridHours(workHoursQuery.data?.days, dayHoursWithItems),
    [workHoursQuery.data, dayHoursWithItems],
  );

  // Calculate 7-day range for day selector strip
  const daysList = useMemo(() => {
    const days: { dateStr: string; weekday: string; dayNum: string; count: number }[] = [];
    const start = new Date(currentDateFrom + "T00:00:00");
    const end = new Date(currentDateTo + "T23:59:59");

    const current = new Date(start);
    while (current <= end && days.length < 14) {
      const dateStr = formatLocalDate(current);
      const weekday = current.toLocaleDateString("pt-BR", { weekday: "short" }).replace(".", "");
      const dayNum = current.getDate().toString();

      // Count appointments on this day
      const count = items.filter((it) => {
        const itemDate = formatLocalDate(new Date(it.scheduled_at));
        return itemDate === dateStr;
      }).length;

      days.push({ dateStr, weekday, dayNum, count });
      current.setDate(current.getDate() + 1);
    }
    return days;
  }, [currentDateFrom, currentDateTo, items]);

  // Appointments on currently selected date
  const dayAppointments = useMemo(() => {
    return items.filter((it) => {
      const itemDate = formatLocalDate(new Date(it.scheduled_at));
      return itemDate === selectedDate;
    });
  }, [items, selectedDate]);

  // Group appointments by hour slot
  const appointmentsByHour = useMemo(() => {
    const map = new Map<number, AgendaItem[]>();
    for (const h of operatingHours) {
      map.set(h, []);
    }

    for (const appt of dayAppointments) {
      const hour = new Date(appt.scheduled_at).getHours();
      const existing = map.get(hour) || [];
      existing.push(appt);
      map.set(hour, existing);
    }
    return map;
  }, [dayAppointments, operatingHours]);

  // RA-05: passo da grade (15/30/60 min) lembrado neste aparelho.
  const [gridStep, setGridStep] = useState<GridStep>(() => {
    const saved = Number(localStorage.getItem("agenda_grid_step"));
    return (GRID_STEPS as readonly number[]).includes(saved) ? (saved as GridStep) : DEFAULT_GRID_STEP;
  });
  function chooseGridStep(step: GridStep) {
    setGridStep(step);
    localStorage.setItem("agenda_grid_step", String(step));
  }

  // Linhas da grade respeitando a duração de cada atendimento.
  const timelineRows = useMemo(
    () =>
      gridRows(
        operatingHours,
        dayAppointments.map((a) => {
          const d = new Date(a.scheduled_at);
          return { startMinutes: d.getHours() * 60 + d.getMinutes(), durationMinutes: a.duration_minutes };
        }),
        gridStep,
      ),
    [operatingHours, dayAppointments, gridStep],
  );

  // Group items by day for the month grid (currentDateFrom/To already cover
  // full weeks, padding included, when defaultViewType === "month")
  const itemsByDate = useMemo(() => {
    const map = new Map<string, AgendaItem[]>();
    for (const item of items) {
      const dateStr = formatLocalDate(new Date(item.scheduled_at));
      const existing = map.get(dateStr) || [];
      existing.push(item);
      map.set(dateStr, existing);
    }
    for (const list of map.values()) {
      list.sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at));
    }
    return map;
  }, [items]);

  const monthGridCells = useMemo(() => {
    if (!monthCursor) return [];
    const referenceMonth = monthCursor.getMonth();
    const cells: { dateStr: string; dayNum: number; inCurrentMonth: boolean }[] = [];
    const cursor = new Date(currentDateFrom + "T00:00:00");
    const end = new Date(currentDateTo + "T00:00:00");
    while (cursor <= end) {
      cells.push({
        dateStr: formatLocalDate(cursor),
        dayNum: cursor.getDate(),
        inCurrentMonth: cursor.getMonth() === referenceMonth,
      });
      cursor.setDate(cursor.getDate() + 1);
    }
    return cells;
  }, [currentDateFrom, currentDateTo, monthCursor]);

  const monthLabel = monthCursor
    ? monthCursor.toLocaleDateString("pt-BR", { month: "long", year: "numeric" })
    : "";

  // Calculate occupancy statistics for the selected day
  const busyHoursCount = Array.from(appointmentsByHour.values()).filter((arr) => arr.length > 0).length;
  const totalSlots = operatingHours.length;
  const occupancyPercentage = Math.round((busyHoursCount / totalSlots) * 100);

  // Navigate back/forward by 1 day
  function handleNavigateDay(delta: number) {
    const curr = new Date(selectedDate + "T00:00:00");
    curr.setDate(curr.getDate() + delta);
    setSelectedDate(formatLocalDate(curr));
  }

  const selectedDateObj = new Date(selectedDate + "T00:00:00");
  const selectedDateFormatted = selectedDateObj.toLocaleDateString("pt-BR", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });

  return (
    <div className={styles.container}>
      {/* Top Toolbar: View Switcher & Day Navigation */}
      <div className={styles.toolbar}>
        <div className={styles.viewSwitchGroup}>
          <button
            type="button"
            className={viewType === "timeline" ? `${styles.viewSwitchBtn} ${styles.viewSwitchBtnActive}` : styles.viewSwitchBtn}
            onClick={() => setViewType("timeline")}
          >
            <IconCalendar width="15" height="15" />
            <span>Grade Visual de Horários</span>
          </button>
          <button
            type="button"
            className={viewType === "list" ? `${styles.viewSwitchBtn} ${styles.viewSwitchBtnActive}` : styles.viewSwitchBtn}
            onClick={() => setViewType("list")}
          >
            <span>Lista Cronológica</span>
          </button>
          {monthCursor && (
            <button
              type="button"
              className={viewType === "month" ? `${styles.viewSwitchBtn} ${styles.viewSwitchBtnActive}` : styles.viewSwitchBtn}
              onClick={() => setViewType("month")}
            >
              <IconCalendar width="15" height="15" />
              <span>Calendário Mensal</span>
            </button>
          )}
        </div>

        {viewType === "month" && monthCursor && onNavigateMonth ? (
          <div className={styles.navigationBar}>
            <button
              type="button"
              className={styles.navBtn}
              onClick={() => onNavigateMonth(-1)}
              title="Mês anterior"
            >
              ←
            </button>
            <span className={styles.currentDateLabel} style={{ textTransform: "capitalize" }}>
              {monthLabel}
            </span>
            <button
              type="button"
              className={styles.navBtn}
              onClick={() => onNavigateMonth(1)}
              title="Próximo mês"
            >
              →
            </button>
          </div>
        ) : (
          <div className={styles.navigationBar}>
            <button
              type="button"
              className={styles.navBtn}
              onClick={() => handleNavigateDay(-1)}
              title="Dia anterior"
            >
              ←
            </button>
            <span className={styles.currentDateLabel}>
              {selectedDate === todayStr ? "Hoje, " : ""}
              {selectedDateObj.toLocaleDateString("pt-BR", { day: "numeric", month: "short" })}
            </span>
            <button
              type="button"
              className={styles.navBtn}
              onClick={() => handleNavigateDay(1)}
              title="Próximo dia"
            >
              →
            </button>
            {selectedDate !== todayStr && (
              <button
                type="button"
                className={styles.navBtn}
                onClick={() => setSelectedDate(todayStr)}
              >
                Hoje
              </button>
            )}
          </div>
        )}
      </div>

      {/* Day Selector Strip with Occupancy badges */}
      {viewType !== "month" && (
      <div className={styles.dayStrip}>
        {daysList.map((day) => {
          const isActive = day.dateStr === selectedDate;
          const isToday = day.dateStr === todayStr;

          return (
            <div
              key={day.dateStr}
              className={isActive ? `${styles.dayStripCard} ${styles.dayStripCardActive}` : styles.dayStripCard}
              onClick={() => setSelectedDate(day.dateStr)}
            >
              <span className={styles.dayStripWeekday}>
                {isToday ? "Hoje" : day.weekday}
              </span>
              <span className={styles.dayStripDate}>{day.dayNum}</span>
              <span
                className={
                  day.count === 0
                    ? `${styles.dayStripOccupancy} ${styles.dayStripOccupancyFree}`
                    : `${styles.dayStripOccupancy} ${styles.dayStripOccupancyBusy}`
                }
              >
                {day.count === 0 ? "Livre" : `${day.count} agend.`}
              </span>
            </div>
          );
        })}
      </div>
      )}

      {/* Occupancy Indicator Bar */}
      {viewType !== "month" && (
      <div className={styles.occupancyBar}>
        <div className={styles.occupancyInfo}>
          <span className={styles.occupancyLabel}>Ocupação em {selectedDateFormatted}:</span>
          <span
            className={
              occupancyPercentage >= 75
                ? `${styles.occupancyBadge} ${styles.occupancyBadgeHigh}`
                : occupancyPercentage >= 30
                ? `${styles.occupancyBadge} ${styles.occupancyBadgeNormal}`
                : `${styles.occupancyBadge} ${styles.occupancyBadgeLow}`
            }
          >
            {occupancyPercentage}% Ocupada ({busyHoursCount} de {totalSlots} horários)
          </span>
        </div>

        <div className={styles.occupancyProgressContainer}>
          <div className={styles.progressBarBg}>
            <div
              className={styles.progressBarFill}
              style={{ width: `${occupancyPercentage}%` }}
            />
          </div>
        </div>

        <div className={styles.legend}>
          <div className={styles.legendItem}>
            <span className={styles.legendDot} style={{ background: "var(--accent)" }} />
            <span>Sessão</span>
          </div>
          <div className={styles.legendItem}>
            <span className={styles.legendDot} style={{ background: "var(--warning)" }} />
            <span>Reserva</span>
          </div>
          <div className={styles.legendItem}>
            <span className={styles.legendDot} style={{ background: "var(--success)" }} />
            <span>Concluído</span>
          </div>
          <div className={styles.legendItem}>
            <span className={styles.legendDot} style={{ background: "var(--border-input)" }} />
            <span>Livre</span>
          </div>
        </div>
      </div>
      )}

      {/* VIEW 0: Month Calendar Grid */}
      {viewType === "month" && (
        <div className={styles.monthGridWrapper}>
          <div className={styles.monthWeekdayRow}>
            {WEEKDAY_LABELS.map((label) => (
              <div key={label} className={styles.monthWeekdayCell}>
                {label}
              </div>
            ))}
          </div>
          <div className={styles.monthGrid}>
            {monthGridCells.map((cell) => {
              const dayItems = itemsByDate.get(cell.dateStr) || [];
              const isToday = cell.dateStr === todayStr;
              const cellClass = [
                styles.monthCell,
                !cell.inCurrentMonth ? styles.monthCellOutside : "",
                isToday ? styles.monthCellToday : "",
              ]
                .filter(Boolean)
                .join(" ");

              return (
                <div
                  key={cell.dateStr}
                  className={cellClass}
                  onClick={() => {
                    setSelectedDate(cell.dateStr);
                    setViewType("timeline");
                  }}
                >
                  <span className={styles.monthCellDayNum}>{cell.dayNum}</span>
                  <div className={styles.monthCellItems}>
                    {dayItems.slice(0, 3).map((item) => {
                      const dt = new Date(item.scheduled_at);
                      const timeStr = dt.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
                      let dotClass = styles.monthItemScheduled;
                      if (item.status === "COMPLETED") dotClass = styles.monthItemCompleted;
                      else if (item.status === "NO_SHOW") dotClass = styles.monthItemNoShow;
                      else if (item.type === "BOOKING") dotClass = styles.monthItemBooking;

                      return (
                        <span key={`${item.type}-${item.id}`} className={`${styles.monthItemChip} ${dotClass}`}>
                          {timeStr} {item.patient_name}
                        </span>
                      );
                    })}
                    {dayItems.length > 3 && (
                      <span className={styles.monthMoreLabel}>+{dayItems.length - 3} mais</span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* VIEW 1: Visual Hourly Timeline Grid */}
      {viewType === "timeline" && (
        <div className={styles.timelineGridWrapper}>
          <div className={styles.timelineGrid}>
            <div className={styles.stepPicker} role="group" aria-label="Tamanho do horário na grade">
              <span>Grade:</span>
              {GRID_STEPS.map((step) => (
                <button
                  key={step}
                  type="button"
                  className={`${styles.stepBtn} ${gridStep === step ? styles.stepBtnActive : ""}`}
                  aria-pressed={gridStep === step}
                  onClick={() => chooseGridStep(step)}
                >
                  {step === 60 ? "1 h" : `${step} min`}
                </button>
              ))}
            </div>
            {timelineRows.map((row) => {
              // Linha coberta por um atendimento mais longo: o cartão dele já ocupa o lugar.
              if (row.covered) return null;
              const hour = Math.floor(row.minutes / 60);
              const hourAppointments = row.starting.map((i) => dayAppointments[i]);
              const hourStr = formatRowTime(row.minutes);
              const slotISO = `${selectedDate}T${hourStr}`;

              return (
                <div key={row.minutes} className={styles.timeRow}>
                  <div className={styles.timeCol}>
                    <span className={styles.timeLabel}>{hourStr}</span>
                    {row.minutes % 60 === 0 && (
                      <span className={styles.timePeriod}>{hour < 12 ? "Manhã" : hour < 18 ? "Tarde" : "Noite"}</span>
                    )}
                  </div>

                  <div className={styles.slotsCol}>
                    {hourAppointments.length === 0 && isPastRow(selectedDate, row.minutes, gridStep) ? (
                      <div className={styles.freeSlot} style={{ opacity: 0.55, cursor: "default" }} aria-label="Horário que já passou">
                        <span className={styles.freeSlotText}>
                          <span>Horário que já passou</span>
                        </span>
                      </div>
                    ) : hourAppointments.length === 0 ? (
                      <div
                        className={styles.freeSlot}
                        onClick={() => onBookSlot(slotISO)}
                      >
                        <span className={styles.freeSlotText}>
                          <IconSparkles width="14" height="14" style={{ color: "var(--text-muted)" }} />
                          <span>Horário Livre para Atendimento</span>
                        </span>
                        <button
                          type="button"
                          className={styles.freeSlotBtn}
                          onClick={(e) => {
                            e.stopPropagation();
                            onBookSlot(slotISO);
                          }}
                        >
                          <IconPlus width="13" height="13" />
                          <span>Agendar neste horário</span>
                        </button>
                      </div>
                    ) : (
                      hourAppointments.map((item) => {
                        const dt = new Date(item.scheduled_at);
                        const timeFormatted = dt.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

                        let cardClass = styles.cardScheduled;
                        if (item.status === "COMPLETED") cardClass = styles.cardCompleted;
                        else if (item.status === "NO_SHOW") cardClass = styles.cardNoShow;
                        else if (item.type === "BOOKING") cardClass = styles.cardBooking;

                        return (
                          <div key={`${item.type}-${item.id}`} className={`${styles.appointmentCard} ${cardClass}`}>
                            <div className={styles.cardHeader}>
                              <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                                <span style={{ fontSize: "13px", fontWeight: "700", color: "var(--text-h)" }}>{timeFormatted}</span>
                                <span className={styles.patientName}>{item.patient_name}</span>
                              </div>
                              <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                                {item.confirmed_at && (
                                  <span style={{ fontSize: "11px", fontWeight: "600", padding: "2px 6px", borderRadius: "4px", background: "var(--success-bg)", color: "var(--success)", display: "inline-flex", alignItems: "center", gap: "3px" }}>
                                    <IconCheck width="12" height="12" /> Confirmado
                                  </span>
                                )}
                                <span className={styles.badgeModality}>
                                  {item.modality === "REMOTE" ? "Remoto" : "Presencial"}
                                </span>
                              </div>
                            </div>

                            <div className={styles.cardBody}>
                              <span className={styles.procedureName}>
                                {item.procedure_name}
                                {item.professional_name ? ` • ${item.professional_name}` : ""}
                              </span>
                              {item.type === "SESSION" && item.sequence_number && item.total_sessions && (
                                <span className={styles.sessionProgress}>
                                  Sessão {item.sequence_number} de {item.total_sessions}
                                </span>
                              )}
                              {item.type === "BOOKING" && (
                                <span className={styles.sessionProgress} style={{ color: "var(--warning)" }}>
                                  Reserva · venda ainda não registrada
                                </span>
                              )}
                              {item.note && (
                                <span className={styles.sessionProgress}>Obs: {item.note}</span>
                              )}
                              <RiskAlertChip alerts={item.risk_alerts} />
                            </div>

                            <div className={styles.cardActions}>
                              {!isOwn(item) && (
                                <span style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                                  Agenda de {item.professional_name ?? "outra profissional"}: só ela pode alterar este atendimento.
                                </span>
                              )}
                              {isOwn(item) && !item.confirmed_at && (item.status === "SCHEDULED" || item.type === "BOOKING") && (
                                <>
                                  {(() => {
                                    const rawPhone = item.patient_phone?.replace(/\D/g, "") || "";
                                    const phoneFormatted = rawPhone.length >= 10 && !rawPhone.startsWith("55") ? `55${rawPhone}` : rawPhone;
                                    const msg = `Oi ${item.patient_name}! Tudo bem? Passando para confirmar seu horário de ${item.procedure_name} no dia ${new Date(item.scheduled_at).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })} às ${timeFormatted}. Podemos confirmar? ✨`;
                                    const waUrl = phoneFormatted ? `https://api.whatsapp.com/send?phone=${phoneFormatted}&text=${encodeURIComponent(msg)}` : null;

                                    return (
                                      <>
                                        {waUrl && (
                                          <a
                                            href={waUrl}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className={styles.btnActionWhatsApp}
                                            title="Enviar mensagem de confirmação no WhatsApp"
                                          >
                                            <IconWhatsApp width="12" height="12" />
                                            <span>WhatsApp</span>
                                          </a>
                                        )}
                                        <button
                                          type="button"
                                          className={styles.btnActionConfirm}
                                          onClick={() => handleConfirmAttendance(item)}
                                          disabled={confirmMutation.isPending}
                                          title="Marcar presença confirmada"
                                        >
                                          <IconCheck width="12" height="12" />
                                          <span>Confirmar</span>
                                        </button>
                                      </>
                                    );
                                  })()}
                                </>
                              )}

                              {isOwn(item) && item.type === "BOOKING" && (
                                <button
                                  type="button"
                                  className={styles.btnActionSmall}
                                  onClick={() => onConvertBooking(item)}
                                >
                                  💳 {chargeLabel(item)}
                                </button>
                              )}

                              {isOwn(item) && item.type === "SESSION" && item.status === "SCHEDULED" && (
                                <>
                                  <button
                                    type="button"
                                    className={styles.btnActionComplete}
                                    onClick={() => onUpdateSessionStatus(item, "COMPLETED")}
                                  >
                                    <IconCheck width="12" height="12" />
                                    <span>Concluir</span>
                                  </button>
                                  <button
                                    type="button"
                                    className={styles.btnActionSmall}
                                    onClick={() => onUpdateSessionStatus(item, "NO_SHOW")}
                                  >
                                    <IconAlertTriangle width="12" height="12" />
                                    <span>Falta</span>
                                  </button>
                                </>
                              )}

                              {isOwn(item) && (item.type === "BOOKING" || item.status === "SCHEDULED" || item.status === "CONFIRMED") && (
                                <button
                                  type="button"
                                  className={styles.btnActionSmall}
                                  onClick={() => onRescheduleItem(item)}
                                >
                                  <span>Remarcar</span>
                                </button>
                              )}

                              {isOwn(item) && (item.type === "BOOKING" || item.status === "SCHEDULED" || item.status === "CONFIRMED") && (
                                <button
                                  type="button"
                                  className={styles.btnActionSmall}
                                  onClick={() => onCancelItem(item)}
                                >
                                  <span>Cancelar</span>
                                </button>
                              )}

                              {item.status === "COMPLETED" && (
                                <span style={{ fontSize: "12px", color: "var(--success)", fontWeight: "600", display: "inline-flex", alignItems: "center", gap: "4px" }}>
                                  <IconCheck width="14" height="14" /> Concluído
                                </span>
                              )}

                              {item.status === "NO_SHOW" && (
                                <span style={{ fontSize: "12px", color: "var(--danger)", fontWeight: "600" }}>
                                  Não compareceu (Falta)
                                </span>
                              )}
                            </div>
                          </div>
                        );
                      })
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* VIEW 2: Chronological Detailed List */}
      {viewType === "list" && (
        <ul className="list agenda-list">
          {items.length === 0 ? (
            <li className="list__item" style={{ padding: "32px", textAlign: "center", color: "var(--text-muted)" }}>
              Nenhum agendamento encontrado no período.
            </li>
          ) : (
            items.map((item) => {
              const dt = new Date(item.scheduled_at);
              const timeStr = dt.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
              const dateFormatted = dt.toLocaleDateString("pt-BR", { weekday: "short", day: "numeric", month: "short" });

              return (
                <li key={`${item.type}-${item.id}`} className="list__item agenda-item">
                  <div className="agenda-item__time-block" style={{ padding: "14px", display: "flex", flexDirection: "column", gap: "2px" }}>
                    <span style={{ fontSize: "16px", fontWeight: "700", color: "var(--text-h)" }}>{timeStr}</span>
                    <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>{dateFormatted}</span>
                  </div>

                  <div className="agenda-item__main" style={{ flex: 1, padding: "14px" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap", marginBottom: "4px" }}>
                      <strong style={{ fontSize: "15px", color: "var(--text-h)" }}>{item.patient_name}</strong>
                      <span className="badge badge--neutral">
                        {item.modality === "REMOTE" ? "Remoto" : "Presencial"}
                      </span>
                      {item.type === "BOOKING" && (
                        <span className="badge badge--warning">Reserva · sem venda</span>
                      )}
                      {item.confirmed_at && (
                        <span className="badge badge--success">Confirmado</span>
                      )}
                      {item.type === "SESSION" && item.sequence_number && item.total_sessions && (
                        <span className="badge badge--success">
                          Sessão {item.sequence_number} de {item.total_sessions}
                        </span>
                      )}
                    </div>

                    <div style={{ fontSize: "13.5px", color: "var(--text)" }}>
                      <span>{item.procedure_name}{item.professional_name ? ` • ${item.professional_name}` : ""}</span>
                      {item.note && <span style={{ color: "var(--text-muted)", marginLeft: "8px" }}>Obs: {item.note}</span>}
                    </div>
                    <RiskAlertChip alerts={item.risk_alerts} />
                  </div>

                  <div style={{ padding: "14px", display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                    {!isOwn(item) && (
                      <span style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                        Agenda de {item.professional_name ?? "outra profissional"}: só ela pode alterar este atendimento.
                      </span>
                    )}
                    {isOwn(item) && !item.confirmed_at && (item.status === "SCHEDULED" || item.type === "BOOKING") && (
                      <>
                        {(() => {
                          const rawPhone = item.patient_phone?.replace(/\D/g, "") || "";
                          const phoneFormatted = rawPhone.length >= 10 && !rawPhone.startsWith("55") ? `55${rawPhone}` : rawPhone;
                          const msg = `Oi ${item.patient_name}! Tudo bem? Passando para confirmar seu horário de ${item.procedure_name} no dia ${dt.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })} às ${timeStr}. Podemos confirmar? ✨`;
                          const waUrl = phoneFormatted ? `https://api.whatsapp.com/send?phone=${phoneFormatted}&text=${encodeURIComponent(msg)}` : null;

                          return (
                            <>
                              {waUrl && (
                                <a
                                  href={waUrl}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className={styles.btnActionWhatsApp}
                                  title="Enviar mensagem de confirmação no WhatsApp"
                                >
                                  <IconWhatsApp width="13" height="13" />
                                  <span>WhatsApp</span>
                                </a>
                              )}
                              <button
                                type="button"
                                className={styles.btnActionConfirm}
                                onClick={() => handleConfirmAttendance(item)}
                                disabled={confirmMutation.isPending}
                                title="Marcar presença confirmada"
                              >
                                <IconCheck width="13" height="13" />
                                <span>Confirmar</span>
                              </button>
                            </>
                          );
                        })()}
                      </>
                    )}
                    {isOwn(item) && item.type === "BOOKING" && (
                      <button
                        type="button"
                        onClick={() => onConvertBooking(item)}
                        className="button button--secondary tap-target"
                      >
                        💳 {chargeLabel(item)}
                      </button>
                    )}

                    {isOwn(item) && item.type === "SESSION" && item.status === "SCHEDULED" && (
                      <div style={{ display: "flex", gap: "6px" }}>
                        <button
                          type="button"
                          onClick={() => onUpdateSessionStatus(item, "COMPLETED")}
                          className="button tap-target"
                        >
                          <IconCheck width="14" height="14" />
                          <span>Concluir</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => onUpdateSessionStatus(item, "NO_SHOW")}
                          className="button button--ghost tap-target"
                        >
                          Falta
                        </button>
                      </div>
                    )}

                    {isOwn(item) && (item.type === "BOOKING" || item.status === "SCHEDULED" || item.status === "CONFIRMED") && (
                      <button
                        type="button"
                        onClick={() => onRescheduleItem(item)}
                        className="button button--ghost tap-target"
                      >
                        Remarcar
                      </button>
                    )}

                    {isOwn(item) && (item.type === "BOOKING" || item.status === "SCHEDULED" || item.status === "CONFIRMED") && (
                      <button
                        type="button"
                        onClick={() => onCancelItem(item)}
                        className="button button--ghost tap-target"
                      >
                        Cancelar
                      </button>
                    )}
                  </div>
                </li>
              );
            })
          )}
        </ul>
      )}
    </div>
  );
}
