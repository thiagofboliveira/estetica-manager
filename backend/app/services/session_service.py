from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core import signed_links
from app.core.config import settings
from app.core.money import money
from app.core.tz import today_in_timezone
from app.domain.bookings.enums import BookingStatus
from app.domain.messaging.templates import (
    build_confirmation_message,
    build_reminder_message,
    build_reschedule_message,
    build_whatsapp_link,
    day_label,
)
from app.domain.retention.enums import ReturnOpportunityStatus
from app.domain.retention.opportunity_rules import calculate_due_date
from app.domain.sales.session_state_machine import SessionStatus, validate_transition
from app.models.return_opportunity import ReturnOpportunity
from app.models.session import Session
from app.models.supply import MovementType, Supply, SupplyMovement
from app.repositories.anamnesis import AnamnesisSubmissionRepository
from app.repositories.booking import BookingRepository
from app.repositories.patient import PatientRepository
from app.repositories.procedure import ProcedureRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.return_opportunity import ReturnOpportunityRepository
from app.repositories.sale import SaleRepository
from app.repositories.sale_item import SaleItemRepository
from app.repositories.session import SessionRepository
from app.schemas.session import (
    AgendaItemOut,
    OpenPackageOut,
    SessionUpdate,
    UnconfirmedSessionOut,
)


def _confirm_url(kind: str, professional_id: UUID, entity_id: UUID) -> str | None:
    """Link para a paciente confirmar sozinha (PV-01); None sem segredo configurado."""
    token = signed_links.sign(kind, professional_id, entity_id)
    if token is None:
        return None
    return f"{settings.FRONTEND_URL.rstrip('/')}/confirmar/{token}"


class SessionNotFoundError(Exception):
    pass


class SessionService:
    def __init__(
        self,
        session_repo: SessionRepository,
        sale_item_repo: SaleItemRepository,
        sale_repo: SaleRepository,
        procedure_repo: ProcedureRepository,
        patient_repo: PatientRepository,
        booking_repo: BookingRepository,
        return_opportunity_repo: ReturnOpportunityRepository | None = None,
        professional_repo: ProfessionalRepository | None = None,
        anamnesis_repo: AnamnesisSubmissionRepository | None = None,
    ) -> None:
        self._anamnesis = anamnesis_repo
        self._sessions = session_repo
        self._sale_items = sale_item_repo
        self._sales = sale_repo
        self._procedures = procedure_repo
        self._patients = patient_repo
        self._bookings = booking_repo
        self._return_opportunities = return_opportunity_repo
        self._professionals = professional_repo

    def get(self, session_id: UUID) -> Session:
        session = self._sessions.get_by_id(session_id)
        if session is None:
            raise SessionNotFoundError()
        return session

    def update(self, session_id: UUID, dto: SessionUpdate) -> tuple[Session, list[str]]:
        session = self.get(session_id)
        warnings: list[str] = []

        if dto.scheduled_at is not None:
            # Verifica conflitos (aviso, sem bloqueio — MVP v6 §16.3, TASK-033)
            session_conflicts = self._sessions.find_conflicts(
                dto.scheduled_at, exclude_session_id=session.id
            )
            booking_conflicts = self._bookings.find_conflicts(dto.scheduled_at)
            if session_conflicts or booking_conflicts:
                warnings.append(
                    f"Aviso: Já existe atendimento agendado para o horário {dto.scheduled_at.isoformat()}."
                )

            if session.scheduled_at is not None and dto.scheduled_at != session.scheduled_at:
                # Remarcou: a paciente confirmou o horário antigo, não este.
                session.confirmed_at = None
                session.confirmed_via = None
            session.scheduled_at = dto.scheduled_at
            if session.status == SessionStatus.PENDING:
                validate_transition(session.status, SessionStatus.SCHEDULED)
                session.status = SessionStatus.SCHEDULED

        if dto.status is not None and dto.status != session.status:
            validate_transition(session.status, dto.status)
            session.status = dto.status

            if dto.status == SessionStatus.COMPLETED:
                if session.completed_at is None:
                    session.completed_at = datetime.now(UTC)

                # Dá baixa automática nos insumos da ficha técnica e calcula o custo real
                self._consume_procedure_supplies(session)

                # Verifica se é a última sessão do item para gerar oportunidade de retorno (TASK-025/TASK-026)
                self._check_and_create_return_opportunity(session)

            elif dto.status == SessionStatus.NO_SHOW:
                # I6: faltar também gera oportunidade — paciente em risco.
                self._create_no_show_opportunity(session)

            elif dto.status == SessionStatus.CANCELLED:
                # Cancelamento pela profissional: sai da agenda e a sessão volta
                # ao saldo do pacote para ser reagendada (CANCELLED -> PENDING).
                validate_transition(session.status, SessionStatus.PENDING)
                session.status = SessionStatus.PENDING
                session.scheduled_at = None
                session.confirmed_at = None
                session.confirmed_via = None

            elif dto.status == SessionStatus.EXPIRED:
                # Recalcula custo realizado da venda excluindo sessões expiradas (T-018a)
                self._recalculate_sale_cost_realized(session.sale_item_id)

        if dto.cost_override is not None:
            session.cost_override = money(dto.cost_override)
            self._recalculate_sale_cost_realized(session.sale_item_id)

        if dto.notes is not None:
            session.notes = dto.notes

        self._sessions.flush()
        return session, warnings

    def _consume_procedure_supplies(self, session: Session) -> Decimal | None:
        """Consome automaticamente os insumos cadastrados na ficha técnica do procedimento (Opção 1)
        e recalcula o custo real realizado da sessão e da venda."""
        sale_item = self._sale_items.get(session.sale_item_id)
        if not sale_item:
            return None

        procedure = self._procedures.get(sale_item.procedure_id)
        if not procedure or not getattr(procedure, "supplies", None):
            return None

        total_realized_cost = Decimal("0.00")

        for ps in procedure.supplies:
            supply = self._sessions._session.get(Supply, ps.supply_id)
            if not supply:
                continue

            qty = ps.quantity
            supply.current_stock -= qty
            unit_cost = supply.cost_price or Decimal("0.00")
            total_realized_cost += (unit_cost * qty)

            movement = SupplyMovement(
                professional_id=session.professional_id,
                clinic_id=supply.clinic_id,
                supply_id=supply.id,
                movement_type=MovementType.EXIT,
                quantity=qty,
                unit_price=supply.cost_price,
                notes=f"Baixa automática (Ficha Técnica): Sessão #{session.sequence_number} de {procedure.name}",
            )
            self._sessions._session.add(movement)

        if total_realized_cost > Decimal("0.00") and session.cost_override is None:
            session.cost_override = money(total_realized_cost)
            self._recalculate_sale_cost_realized(session.sale_item_id)

        return total_realized_cost

    def _check_and_create_return_opportunity(self, session: Session) -> None:
        sale_item = self._sale_items.get(session.sale_item_id)
        if not sale_item:
            return

        all_sessions = self._sessions.list_for_sale_item(sale_item.id)
        # Se todas as outras sessões do item foram concluídas ou expiradas, dispara oportunidade de retorno
        all_finished = all(
            s.id == session.id
            or s.status
            in (
                SessionStatus.COMPLETED,
                SessionStatus.EXPIRED,
                SessionStatus.CANCELLED,
            )
            for s in all_sessions
        )

        if all_finished:
            interval = (
                sale_item.return_interval_applied
                if sale_item.return_interval_applied is not None
                else 0
            )
            if interval > 0 and self._return_opportunities:
                sale = self._sales.get(sale_item.sale_id)
                if sale:
                    # I4: o dia civil é o da profissional, não o do UTC.
                    prof = self._professionals.get_by_id(self._sessions._professional_id)
                    tz = ZoneInfo(prof.timezone if prof and prof.timezone else "America/Sao_Paulo")
                    completed_local = (session.completed_at or datetime.now(UTC)).astimezone(tz)
                    due = calculate_due_date(completed_local.date(), interval)
                    # Verifica se já não existe oportunidade idêntica aberta
                    existing = (
                        self._return_opportunities.find_open_for_patient_and_procedure(
                            sale.patient_id, sale_item.procedure_id
                        )
                    )
                    if not existing:
                        opp = ReturnOpportunity(
                            patient_id=sale.patient_id,
                            procedure_id=sale_item.procedure_id,
                            source_sale_item_id=sale_item.id,
                            due_date=due,
                            status=ReturnOpportunityStatus.OPEN,
                        )
                        self._return_opportunities.add(opp)

    def _local_today(self) -> date:
        prof = self._professionals.get_by_id(self._sessions._professional_id)
        return today_in_timezone(prof.timezone if prof and prof.timezone else "America/Sao_Paulo")

    def _create_no_show_opportunity(self, session: Session) -> None:
        """Falta -> oportunidade de reagendar, vencendo hoje (dia da profissional)."""
        if not self._return_opportunities:
            return
        sale_item = self._sale_items.get(session.sale_item_id)
        sale = self._sales.get(sale_item.sale_id) if sale_item else None
        if not sale_item or not sale:
            return
        if self._return_opportunities.find_open_for_patient_and_procedure(
            sale.patient_id, sale_item.procedure_id
        ):
            return
        self._return_opportunities.add(
            ReturnOpportunity(
                patient_id=sale.patient_id,
                procedure_id=sale_item.procedure_id,
                source_sale_item_id=sale_item.id,
                due_date=self._local_today(),
                status=ReturnOpportunityStatus.OPEN,
            )
        )

    def _recalculate_sale_cost_realized(self, sale_item_id: UUID) -> None:
        sale_item = self._sale_items.get(sale_item_id)
        if not sale_item:
            return
        sale = self._sales.get(sale_item.sale_id)
        if not sale:
            return

        items = self._sale_items.list_for_sale(sale.id)
        total_realized = money("0.00")

        for item in items:
            sessions = self._sessions.list_for_sale_item(item.id)
            if not sessions:
                continue
            # Cada sessão custa unit_cost_estimated (a venda cria `quantity`
            # sessões, cada uma com esse custo — ver SaleService.create).
            cost_per_session = money(item.unit_cost_estimated)
            for s in sessions:
                if s.status != SessionStatus.EXPIRED:
                    if s.cost_override is not None:
                        total_realized += s.cost_override
                    else:
                        total_realized += cost_per_session

        sale.cost_realized = total_realized

    def get_agenda(
        self, from_date: date, to_date: date | None
    ) -> list[AgendaItemOut]:
        """Agenda do período. `to_date=None` = tudo a partir de `from_date`."""
        prof = self._professionals.get_by_id(self._sessions._professional_id)
        tz_name = prof.timezone if prof and prof.timezone else "America/Sao_Paulo"
        tz = ZoneInfo(tz_name)

        start_dt = datetime.combine(from_date, time.min).replace(tzinfo=tz)
        end_dt = (
            datetime.combine(to_date, time.max).replace(tzinfo=tz)
            if to_date is not None
            else None
        )

        scheduled_sessions = self._sessions.list_scheduled_in_range(start_dt, end_dt)
        scheduled_bookings = self._bookings.list_in_range(
            start_dt, end_dt, status=BookingStatus.SCHEDULED
        )

        agenda: list[AgendaItemOut] = []

        # Cache de items/sales/procedures/patients para evitar N+1 queries
        items_cache = {}
        sales_cache = {}
        procs_cache = {}
        patients_cache = {}

        for sess in scheduled_sessions:
            if not sess.scheduled_at:
                continue
            if sess.sale_item_id not in items_cache:
                items_cache[sess.sale_item_id] = self._sale_items.get(sess.sale_item_id)
            sale_item = items_cache[sess.sale_item_id]
            if not sale_item:
                continue

            if sale_item.sale_id not in sales_cache:
                sales_cache[sale_item.sale_id] = self._sales.get(sale_item.sale_id)
            sale = sales_cache[sale_item.sale_id]
            if not sale:
                continue

            if sale_item.procedure_id not in procs_cache:
                procs_cache[sale_item.procedure_id] = self._procedures.get(
                    sale_item.procedure_id
                )
            proc = procs_cache[sale_item.procedure_id]

            if sale.patient_id not in patients_cache:
                patients_cache[sale.patient_id] = self._patients.get(sale.patient_id)
            patient = patients_cache[sale.patient_id]

            agenda.append(
                AgendaItemOut(
                    id=sess.id,
                    type="SESSION",
                    patient_id=sale.patient_id,
                    patient_name=patient.name if patient else "Paciente",
                    patient_phone=patient.phone if patient else None,
                    procedure_id=sale_item.procedure_id,
                    procedure_name=proc.name if proc else "Procedimento",
                    scheduled_at=sess.scheduled_at,
                    modality=sess.modality,
                    status=sess.status.value,
                    sequence_number=sess.sequence_number,
                    total_sessions=sale_item.quantity,
                    note=sess.notes,
                    confirmed_at=sess.confirmed_at,
                    duration_minutes=proc.duration_minutes if proc else None,
                    consent_whatsapp=bool(patient and patient.consent_whatsapp),
                )
            )

        for b in scheduled_bookings:
            p_name = (
                b.patient.name if b.patient else (b.patient_name_hint or "Contato novo")
            )
            p_phone = b.patient.phone if b.patient else (b.patient_phone or None)
            proc_name = b.procedure.name if b.procedure else "Agendamento Provisório"
            agenda.append(
                AgendaItemOut(
                    id=b.id,
                    type="BOOKING",
                    patient_id=b.patient_id,
                    patient_name=p_name,
                    patient_phone=p_phone,
                    procedure_id=b.procedure_id,
                    procedure_name=proc_name,
                    scheduled_at=b.scheduled_at,
                    modality=b.modality,
                    status=b.status.value,
                    note=b.note,
                    confirmed_at=b.confirmed_at,
                    duration_minutes=b.procedure.duration_minutes if b.procedure else None,
                    consent_whatsapp=bool(b.patient and b.patient.consent_whatsapp),
                )
            )

        self._attach_risk_alerts(agenda)
        self._attach_confirmation_messages(agenda, tz_name)
        agenda.sort(key=lambda item: item.scheduled_at)
        return agenda

    def _attach_risk_alerts(self, agenda: list[AgendaItemOut]) -> None:
        """Preenche risk_alerts dos itens com UMA consulta para a agenda inteira."""
        if self._anamnesis is None or not agenda:
            return
        patient_ids = list({i.patient_id for i in agenda if i.patient_id})
        booking_ids = [i.id for i in agenda if i.type == "BOOKING"]
        by_patient, by_booking = self._anamnesis.risk_alerts_for(patient_ids, booking_ids)
        filled_patients, filled_bookings = self._anamnesis.submitted_for(patient_ids, booking_ids)
        for item in agenda:
            item.has_anamnesis = (item.patient_id in filled_patients) or (
                item.type == "BOOKING" and item.id in filled_bookings
            )
            alerts = list(by_patient.get(item.patient_id, [])) if item.patient_id else []
            if item.type == "BOOKING":
                alerts += [a for a in by_booking.get(item.id, []) if a not in alerts]
            item.risk_alerts = alerts

    def _attach_confirmation_messages(self, agenda: list[AgendaItemOut], tz_name: str) -> None:
        """Mensagem de confirmação para todo atendimento futuro ainda ativo, de qualquer dia
        (não só o de amanhã): "hoje", "amanhã" ou "na quinta (17/12)" no fuso dela (I4)."""
        tz = ZoneInfo(tz_name)
        today = today_in_timezone(tz_name)
        now = datetime.now(UTC)
        professional_id = self._sessions._professional_id
        for item in agenda:
            if item.scheduled_at < now or item.status not in ("SCHEDULED", "CONFIRMED"):
                continue
            local = item.scheduled_at.astimezone(tz)
            day = day_label(local.date(), today)
            if item.confirmed_at is not None:
                # Já confirmou: pedir de novo soa estranho; vai um lembrete.
                item.confirmation_message = build_reminder_message(
                    item.patient_name, item.procedure_name, local.strftime("%H:%M"), day
                )
                continue
            kind = "B" if item.type == "BOOKING" else "S"
            item.confirmation_message = build_confirmation_message(
                item.patient_name,
                item.procedure_name,
                local.strftime("%H:%M"),
                _confirm_url(kind, professional_id, item.id),
                day=day,
            )

    def reschedule_message(self, item_id: UUID) -> str:
        """Mensagem de remarcação de uma sessão ou reserva, com o link de confirmação.

        Usa a própria agenda do dia novo para nome, procedimento e tipo: a mensagem
        sai igual à que a agenda mostraria. Dia e hora no fuso dela (I4)."""
        prof = self._professionals.get_by_id(self._sessions._professional_id)
        tz_name = prof.timezone if prof and prof.timezone else "America/Sao_Paulo"
        session = self._sessions.get_by_id(item_id)
        booking = None if session else self._bookings.get_by_id(item_id)
        when = session.scheduled_at if session else (booking.scheduled_at if booking else None)
        if when is None:
            raise SessionNotFoundError("Atendimento não encontrado.")
        local = when.astimezone(ZoneInfo(tz_name))
        item = next(
            (i for i in self.get_agenda(local.date(), local.date()) if i.id == item_id), None
        )
        if item is None:
            # Cancelado, concluído ou sem dados para montar a mensagem.
            raise SessionNotFoundError("Atendimento não está mais agendado.")
        kind = "B" if item.type == "BOOKING" else "S"
        return build_reschedule_message(
            item.patient_name,
            item.procedure_name,
            local.strftime("%H:%M"),
            day_label(local.date(), today_in_timezone(tz_name)),
            _confirm_url(kind, self._sessions._professional_id, item.id),
        )

    def list_awaiting_outcome(self, days_back: int = 30) -> list[AgendaItemOut]:
        """Atendimentos que já passaram e seguem "agendados": sem desfecho (concluído,
        falta ou cancelado) não nasce oportunidade de retorno (I6) nem há baixa de estoque.

        O "hoje" e o "agora" são os da profissional (I4).
        """
        prof = self._professionals.get_by_id(self._sessions._professional_id)
        tz_name = prof.timezone if prof and prof.timezone else "America/Sao_Paulo"
        today = today_in_timezone(tz_name)
        now = datetime.now(UTC)
        items = self.get_agenda(today - timedelta(days=days_back), today)
        waiting = [
            i
            for i in items
            if i.scheduled_at < now and i.status in ("SCHEDULED", "CONFIRMED")
        ]
        waiting.sort(key=lambda i: i.scheduled_at, reverse=True)
        return waiting

    def get_aggregated_agenda(
        self,
        *,
        professional_ids: list[UUID],
        from_date: date,
        to_date: date | None,
    ) -> list[AgendaItemOut]:
        from app.db.session import tenant_session
        from app.repositories.booking import BookingRepository
        from app.repositories.patient import PatientRepository
        from app.repositories.procedure import ProcedureRepository
        from app.repositories.professional import ProfessionalRepository
        from app.repositories.return_opportunity import ReturnOpportunityRepository
        from app.repositories.sale import SaleRepository
        from app.repositories.sale_item import SaleItemRepository
        from app.repositories.session import SessionRepository

        all_agenda: list[AgendaItemOut] = []
        for pid in professional_ids:
            with tenant_session(pid) as sess:
                p_repo = ProfessionalRepository(sess, pid)
                prof = p_repo.get_by_id(pid)
                prof_name = prof.name if prof else "Profissional"

                sess_service = SessionService(
                    session_repo=SessionRepository(sess, pid),
                    sale_item_repo=SaleItemRepository(sess, pid),
                    sale_repo=SaleRepository(sess, pid),
                    procedure_repo=ProcedureRepository(sess, pid),
                    patient_repo=PatientRepository(sess, pid),
                    booking_repo=BookingRepository(sess, pid),
                    return_opportunity_repo=ReturnOpportunityRepository(sess, pid),
                    professional_repo=p_repo,
                )
                items = sess_service.get_agenda(from_date, to_date)
                for item in items:
                    item.professional_id = pid
                    item.professional_name = prof_name
                    all_agenda.append(item)

        all_agenda.sort(key=lambda x: x.scheduled_at)
        return all_agenda

    def get_open_packages(self) -> list[OpenPackageOut]:
        pending_sessions = self._sessions.list_open_package_sessions()
        grouped: dict[UUID, list[Session]] = {}
        for s in pending_sessions:
            grouped.setdefault(s.sale_item_id, []).append(s)

        result: list[OpenPackageOut] = []

        for sale_item_id, p_sessions in grouped.items():
            sale_item = self._sale_items.get(sale_item_id)
            if not sale_item:
                continue
            sale = self._sales.get(sale_item.sale_id)
            if not sale:
                continue
            patient = self._patients.get(sale.patient_id)
            proc = self._procedures.get(sale_item.procedure_id)

            all_sessions = self._sessions.list_for_sale_item(sale_item_id)
            completed_sessions = [
                s for s in all_sessions if s.status == SessionStatus.COMPLETED
            ]
            last_completed = (
                max(
                    (s.completed_at for s in completed_sessions if s.completed_at),
                    default=None,
                )
                if completed_sessions
                else None
            )

            p_sessions.sort(key=lambda s: s.sequence_number)
            next_session_id = p_sessions[0].id if p_sessions else None

            result.append(
                OpenPackageOut(
                    sale_id=sale.id,
                    sale_item_id=sale_item.id,
                    patient_id=sale.patient_id,
                    patient_name=patient.name if patient else "Paciente",
                    patient_phone=patient.phone if patient else None,
                    procedure_id=sale_item.procedure_id,
                    procedure_name=proc.name if proc else "Procedimento",
                    total_sessions=len(all_sessions),
                    used_sessions=len(all_sessions) - len(p_sessions),
                    pending_sessions=len(p_sessions),
                    last_session_completed_at=last_completed,
                    next_pending_session_id=next_session_id,
                )
            )

        result.sort(
            key=lambda pkg: (
                -pkg.pending_sessions,
                pkg.last_session_completed_at or datetime.min.replace(tzinfo=UTC),
            )
        )
        return result

    def confirm(self, session_id: UUID) -> Session:
        """Registra a confirmação de presença da sessão (EPIC-S2-02, TASK-BACK-S2-10)."""
        session = self.get(session_id)
        if session.status != SessionStatus.SCHEDULED:
            raise ValueError(
                f"Apenas sessões agendadas podem ser confirmadas (status atual: {session.status.value})."
            )
        session.confirmed_at = datetime.now(UTC)
        session.confirmed_via = "PROFESSIONAL"
        self._sessions.flush()
        return session

    def list_unconfirmed(self) -> list[UnconfirmedSessionOut]:
        """Lista sessões e agendamentos provisórios para amanhã que ainda não foram confirmados (TASK-BACK-S2-06)."""
        professional = self._professionals.get_current()
        tz = ZoneInfo(professional.timezone)
        today = today_in_timezone(professional.timezone)
        tomorrow = today + timedelta(days=1)

        start_dt = datetime.combine(tomorrow, time.min, tzinfo=tz)
        end_dt = datetime.combine(tomorrow, time.max, tzinfo=tz)

        unconfirmed_sessions = self._sessions.list_unconfirmed_in_range(
            start_dt.astimezone(UTC), end_dt.astimezone(UTC)
        )
        bookings = self._bookings.list_in_range(
            start_dt.astimezone(UTC),
            end_dt.astimezone(UTC),
            status=BookingStatus.SCHEDULED,
        )

        result: list[UnconfirmedSessionOut] = []

        for s in unconfirmed_sessions:
            sale_item = self._sale_items.get(s.sale_item_id)
            if not sale_item:
                continue
            sale = self._sales.get(sale_item.sale_id)
            if not sale:
                continue
            patient = self._patients.get(sale.patient_id)
            proc = self._procedures.get(sale_item.procedure_id)

            pat_name = patient.name if patient else "Paciente"
            pat_phone = patient.phone if patient else None
            proc_name = proc.name if proc else "Procedimento"
            consent = patient.consent_whatsapp if patient else False

            sched_local = s.scheduled_at.astimezone(tz) if s.scheduled_at else start_dt
            time_str = sched_local.strftime("%H:%M")

            msg = build_confirmation_message(
                pat_name, proc_name, time_str, _confirm_url("S", professional.id, s.id)
            )
            link = (
                build_whatsapp_link(pat_phone, msg) if consent and pat_phone else None
            )

            result.append(
                UnconfirmedSessionOut(
                    session_id=s.id,
                    type="SESSION",
                    patient_name=pat_name,
                    patient_phone=pat_phone,
                    procedure_name=proc_name,
                    scheduled_at=s.scheduled_at or start_dt,
                    modality=s.modality,
                    whatsapp_link=link,
                    consent_whatsapp=consent,
                    confirmed_at=s.confirmed_at,
                    confirmed_via=s.confirmed_via,
                )
            )

        for b in bookings:
            sched_local = b.scheduled_at.astimezone(tz)
            time_str = sched_local.strftime("%H:%M")

            pat_name = (
                b.patient.name if b.patient else (b.patient_name_hint or "Contato novo")
            )
            pat_phone = b.patient.phone if b.patient else None
            consent = b.patient.consent_whatsapp if b.patient else False

            msg = build_confirmation_message(
                pat_name, "Atendimento", time_str, _confirm_url("B", professional.id, b.id)
            )
            link = (
                build_whatsapp_link(pat_phone, msg) if consent and pat_phone else None
            )

            result.append(
                UnconfirmedSessionOut(
                    session_id=b.id,
                    type="BOOKING",
                    patient_name=pat_name,
                    patient_phone=pat_phone,
                    procedure_name="Atendimento",
                    scheduled_at=b.scheduled_at,
                    modality=b.modality,
                    whatsapp_link=link,
                    consent_whatsapp=consent,
                    confirmed_at=b.confirmed_at,
                    confirmed_via=b.confirmed_via,
                )
            )

        result.sort(key=lambda item: item.scheduled_at)
        return result
