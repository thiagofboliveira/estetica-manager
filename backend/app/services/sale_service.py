"""SaleService — orquestra POST /sales (MVP v6 §11 TASK-015, §12 motor de
lucro).

Camada de orquestração (backend/ENGENHARIA.md §5): busca config +
procedimentos, monta LineItem puro, chama o domínio
(app.domain.financial.calculator), persiste o snapshot congelado e gera
as N sessões. O CÁLCULO em si vive em domain/ — testável sem banco.

Idempotência (T-015a, contrato C-1): mesma Idempotency-Key + mesmo corpo
em 24h -> devolve a MESMA venda (200), nunca cria duplicata. Chave igual
com corpo DIFERENTE é erro 409 (o corpo mudou, a intenção não é a
mesma) — chave diferente com mesmo corpo é uma NOVA venda de propósito
(duplo clique acidental usa a mesma chave; duas vendas legítimas
iguais no mesmo dia usam chaves diferentes, geradas pelo cliente).
"""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from app.core.money import ZERO, money
from app.core.tz import today_in_timezone
from app.domain.bookings.enums import BookingStatus
from app.domain.financial.calculator import (
    FeePayer as CalcFeePayer,
)
from app.domain.financial.calculator import (
    FeeRule as CalcFeeRule,
)
from app.domain.financial.calculator import (
    LineItem as CalcLineItem,
)
from app.domain.financial.calculator import (
    PaymentMethod as CalcPaymentMethod,
)
from app.domain.financial.calculator import (
    PaymentPart,
    SaleCalculationResult,
    SaleParams,
    calculate_sale,
    expected_receipt_date,
)
from app.domain.financial.calculator import (
    SplitBase as CalcSplitBase,
)
from app.domain.financial.dashboard import FixedExpenseForDashboard, monthly_equivalent
from app.domain.financial.price_estimates import WorkDayHours, estimate
from app.domain.loyalty.rules import calculate_earned_points, determine_vip_tier
from app.models.loyalty import LoyaltyTransactionType
from app.models.procedure import ProcedureType
from app.models.sale import Sale, SaleStatus
from app.models.sale_item import SaleItem
from app.models.sale_payment import SalePayment
from app.models.session import Session as SessionModel
from app.models.session import SessionStatus
from app.models.supply import MovementType, Supply, SupplyMovement
from app.repositories.booking import BookingRepository
from app.repositories.financial_settings import FinancialSettingsRepository
from app.repositories.fixed_expense import FixedExpenseRepository
from app.repositories.loyalty_repository import LoyaltyRepository
from app.repositories.patient import PatientRepository
from app.repositories.payment_fee_rule import PaymentFeeRuleRepository
from app.repositories.procedure import ProcedureRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.return_opportunity import ReturnOpportunityRepository
from app.repositories.sale import SaleRepository
from app.repositories.sale_item import SaleItemRepository
from app.repositories.sale_payment import SalePaymentRepository
from app.repositories.schedule import WorkDayRepository
from app.repositories.session import SessionRepository
from app.schemas.sale import SaleCreate, SaleSimulationInput, SaleSimulationOut
from app.services.financial_settings_service import FinancialSettingsService

MAX_BACKDATE_DAYS = 366
IDEMPOTENCY_TTL_HOURS = 24


class PatientNotFoundForSaleError(Exception):
    pass


class ProcedureNotFoundForSaleError(Exception):
    def __init__(self, procedure_id: UUID) -> None:
        self.procedure_id = procedure_id
        super().__init__(f"procedimento não encontrado: {procedure_id}")


class SaleNotFoundError(Exception):
    pass


class BookingNotConvertibleError(Exception):
    """A reserva já foi convertida, cancelada ou marcada como falta."""


class IdempotencyKeyConflictError(Exception):
    """Mesma chave, corpo diferente — a intenção mudou, não é o mesmo
    clique duplicado. 409, nunca silenciosamente ignorado."""


def _hash_body(dto: SaleCreate) -> str:
    # `payments` só entra quando informado: corpo de venda de uma forma só mantém o mesmo hash
    # de antes do RV-02 (retry que atravessa o deploy não vira 409).
    exclude = {"payments"} if dto.payments is None else None
    payload = dto.model_dump(mode="json", exclude=exclude)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class SaleService:
    def __init__(
        self,
        sale_repo: SaleRepository,
        sale_item_repo: SaleItemRepository,
        session_repo: SessionRepository,
        procedure_repo: ProcedureRepository,
        patient_repo: PatientRepository,
        financial_settings_repo: FinancialSettingsRepository,
        payment_fee_rule_repo: PaymentFeeRuleRepository,
        professional_repo: ProfessionalRepository,
        booking_repo: BookingRepository | None = None,
        return_opportunity_repo: ReturnOpportunityRepository | None = None,
        loyalty_repo: LoyaltyRepository | None = None,
        fixed_expense_repo: FixedExpenseRepository | None = None,
        work_day_repo: WorkDayRepository | None = None,
        sale_payment_repo: SalePaymentRepository | None = None,
    ) -> None:
        self._sale_payments = sale_payment_repo
        self._fixed_expenses = fixed_expense_repo
        self._work_days = work_day_repo
        self._sales = sale_repo
        self._sale_items = sale_item_repo
        self._sessions = session_repo
        self._procedures = procedure_repo
        self._patients = patient_repo
        self._financial_settings = financial_settings_repo
        self._payment_fee_rules = payment_fee_rule_repo
        self._professionals = professional_repo
        self._bookings = booking_repo
        self._return_opportunities = return_opportunity_repo
        self._loyalty = loyalty_repo

    def find_existing_by_idempotency_key(self, idempotency_key: str) -> Sale | None:
        """Usado pela rota só para decidir 200 vs 201 na resposta — a
        decisão de negócio (reusar vs conflitar) continua em create()."""
        return self._sales.find_by_idempotency_key(idempotency_key)

    def create(self, dto: SaleCreate, idempotency_key: str | None) -> Sale:
        body_hash = _hash_body(dto)

        if idempotency_key:
            existing = self._sales.find_by_idempotency_key(idempotency_key)
            if existing is not None:
                if existing.idempotency_body_hash != body_hash:
                    raise IdempotencyKeyConflictError()
                age = datetime.now(UTC) - existing.created_at
                if age.total_seconds() <= IDEMPOTENCY_TTL_HOURS * 3600:
                    return existing
                # TTL expirado: libera a chave da venda antiga (o índice único
                # (professional_id, idempotency_key) barraria a nova com 500) e
                # cai para o fluxo normal, criando uma venda nova.
                existing.idempotency_key = None
                existing.idempotency_body_hash = None
                self._sales.flush()

        if self._patients.get(dto.patient_id) is None:
            raise PatientNotFoundForSaleError()

        # Só reserva ainda AGENDADA vira venda. Um link antigo de "cobrar" não pode ressuscitar
        # reserva cancelada nem duplicar a sessão de uma já convertida: a venda herda o horário
        # da reserva, então isto criaria um atendimento vivo na agenda.
        if dto.booking_id and self._bookings:
            booked = self._bookings.get_by_id(dto.booking_id)
            if booked is not None and booked.status != BookingStatus.SCHEDULED:
                raise BookingNotConvertibleError()

        procedures = {
            item.procedure_id: self._procedures.get(item.procedure_id)
            for item in dto.items
        }
        for pid, proc in procedures.items():
            if proc is None:
                raise ProcedureNotFoundForSaleError(pid)

        settings = self._financial_settings_or_default()

        # RV-02: venda dividida. A forma "principal" da venda é a de maior valor (empate: a
        # primeira informada); o detalhe de cada forma vai para sale_payments.
        split = dto.payments or None
        if split:
            if self._sale_payments is None:
                raise RuntimeError("SalePaymentRepository ausente: venda dividida não pode ser gravada")
            main = max(split, key=lambda p: money(p.amount))
            sale_method, sale_installments = main.payment_method, main.installments
        else:
            assert dto.payment_method is not None  # garantido pelo schema
            sale_method, sale_installments = dto.payment_method, dto.installments

        def calc_rules(method) -> list[CalcFeeRule]:
            return [
                CalcFeeRule(
                    installments_min=r.installments_min,
                    installments_max=r.installments_max,
                    fee_percentage=r.fee_percentage,
                    fixed_fee=r.fixed_fee,
                )
                for r in self._payment_fee_rules.list_for_method(method.value)
            ]

        line_items = [
            CalcLineItem(
                unit_price=proc.price,
                quantity=item.quantity,
                unit_cost_estimated=proc.estimated_cost,
                session_costs=[proc.estimated_cost] * item.quantity,
                split_override=proc.split_override,
            )
            for item, proc in ((i, procedures[i.procedure_id]) for i in dto.items)
        ]

        # Converte enum do modelo para o enum puro do domínio (backend/ENGENHARIA.md §5:
        # domain/ não importa models nem schemas).
        params = SaleParams(
            discount_amount=money(dto.discount_amount),
            payment_method=CalcPaymentMethod(sale_method.value),
            installments=sale_installments,
            split_clinic_percentage=settings.split_clinic_percentage,
            split_base=CalcSplitBase(settings.split_base.value),
            fee_payer=CalcFeePayer(settings.fee_payer.value),
            fee_rules=calc_rules(sale_method),
            anticipates_all=settings.anticipates_all,
            anticipation_rate_per_installment=settings.anticipation_rate_per_installment,
        )

        parts = (
            [
                PaymentPart(
                    payment_method=CalcPaymentMethod(p.payment_method.value),
                    installments=p.installments,
                    amount=money(p.amount),
                    fee_rules=calc_rules(p.payment_method),
                )
                for p in split
            ]
            if split
            else None
        )

        result: SaleCalculationResult = calculate_sale(line_items, params, parts)

        prof = self._professionals.get_by_id(self._sales._professional_id)
        tz_name = prof.timezone if prof and prof.timezone else "America/Sao_Paulo"
        today = today_in_timezone(tz_name)

        # Venda lançada depois (RV-03): o dia da venda decide o caixa, o mês do dashboard e a
        # previsão de recebimento. Nunca no futuro; e no máximo ~12 meses para trás.
        sold_on = dto.sold_on or today
        if sold_on > today:
            raise ValueError("A data da venda não pode ser no futuro")
        if sold_on < today - timedelta(days=MAX_BACKDATE_DAYS):
            raise ValueError("Só é possível lançar vendas dos últimos 12 meses")

        def receipt_date(method, installments: int):
            return expected_receipt_date(
                CalcPaymentMethod(method.value),
                sold_on,
                installments,
                anticipates=settings.anticipates_all,
            )

        part_dates = (
            [receipt_date(p.payment_method, p.installments) for p in split] if split else []
        )
        # Venda dividida: "previsão de recebimento" da venda é quando entra a ÚLTIMA parte.
        expected_receipt = (
            max(part_dates) if part_dates else receipt_date(sale_method, sale_installments)
        )

        sale = Sale(
            patient_id=dto.patient_id,
            type=dto.type,
            sold_at=sold_on,
            status=SaleStatus.ACTIVE,
            payment_method=sale_method,
            installments=sale_installments,
            items_total=result.items_total,
            discount_amount=result.discount_amount,
            gross_amount=result.gross_amount,
            split_applied=result.split_rate,
            split_base_applied=settings.split_base,
            split_amount_applied=result.split_amount,
            fee_payer_applied=settings.fee_payer,
            fee_applied=result.fee_rate,
            fee_amount_applied=result.fee_amount,
            fee_amount_charged_applied=result.fee_amount_charged_to_professional,
            cost_provisioned=result.cost_provisioned,
            cost_realized=result.cost_realized,
            net_profit=result.net_profit,
            margin=result.margin,
            expected_receipt_date=expected_receipt,
            notes=dto.notes,
            snapshot_payload={
                **_snapshot_payload(result, settings, part_dates),
                # Venda retroativa usa as taxas e o repasse de HOJE (não há histórico de
                # configuração): fica registrado para quem for auditar o número (I3/I7).
                "retroactive": sold_on != today,
                "recorded_on": today.isoformat(),
            },
            idempotency_key=idempotency_key,
            idempotency_body_hash=body_hash if idempotency_key else None,
        )
        sale = self._sales.add(sale)

        if split and self._sale_payments is not None:
            for position, (part, part_result, part_date) in enumerate(
                zip(split, result.payments, part_dates, strict=True)
            ):
                self._sale_payments.add(
                    SalePayment(
                        sale_id=sale.id,
                        position=position,
                        payment_method=part.payment_method,
                        installments=part.installments,
                        amount=part_result.amount,
                        fee_rate=part_result.fee_rate,
                        fee_amount=part_result.fee_amount,
                        anticipated=(
                            part.payment_method.value == "CREDIT" and bool(settings.anticipates_all)
                        ),
                        expected_receipt_date=part_date,
                    )
                )

        # Se a venda veio de um booking, converte na mesma transação (TASK-034b, v7.1 §16.6)
        booking_slot = None
        if dto.booking_id and self._bookings:
            booking = self._bookings.get_by_id(dto.booking_id)
            if booking:
                booking.status = BookingStatus.CONVERTED
                booking.sale_id = sale.id
                booking_slot = booking

        for item_dto, item_result in zip(dto.items, result.items, strict=True):
            proc = procedures[item_dto.procedure_id]
            sale_item = SaleItem(
                sale_id=sale.id,
                procedure_id=proc.id,
                quantity=item_dto.quantity,
                unit_price=proc.price,
                unit_cost_estimated=proc.estimated_cost,
                return_interval_applied=proc.return_interval_days,
                discount_allocated=item_result.discount_allocated,
            )
            sale_item = self._sale_items.add(sale_item)

            # Gera N sessões: PENDING se pacote (saldo, sem data),
            # SCHEDULED se avulso (§11.3/TASK-015). modality copiada de
            # procedure.default_modality NA CRIAÇÃO (v7.1) — nunca
            # resolvida por COALESCE na leitura.
            initial_status = (
                SessionStatus.PENDING
                if dto.type.value == "PACKAGE"
                else SessionStatus.SCHEDULED
            )
            for seq in range(1, item_dto.quantity + 1):
                session = SessionModel(
                    sale_item_id=sale_item.id,
                    sequence_number=seq,
                    status=initial_status,
                    modality=proc.default_modality,
                )
                if booking_slot is not None:
                    # O atendimento já tinha dia e hora: a primeira sessão herda o horário
                    # (e a modalidade e a confirmação) da reserva. Sem isso a sessão nascia
                    # sem data e o atendimento sumia da agenda ao ser cobrado.
                    session.status = SessionStatus.SCHEDULED
                    session.scheduled_at = booking_slot.scheduled_at
                    session.modality = booking_slot.modality
                    session.confirmed_at = booking_slot.confirmed_at
                    session.confirmed_via = booking_slot.confirmed_via
                    booking_slot = None
                self._sessions.add(session)

            # Se for venda de PRODUTO e tiver insumos cadastrados, dá baixa imediata do estoque
            if proc.type == ProcedureType.PRODUCT and getattr(proc, "supplies", None):
                for ps in proc.supplies:
                    supply = self._sales._session.get(Supply, ps.supply_id)
                    if supply:
                        qty = ps.quantity * Decimal(item_dto.quantity)
                        supply.current_stock -= qty
                        movement = SupplyMovement(
                            professional_id=sale.professional_id,
                            clinic_id=supply.clinic_id,
                            supply_id=supply.id,
                            movement_type=MovementType.EXIT,
                            quantity=qty,
                            unit_price=supply.cost_price,
                            notes=f"Baixa automática por venda de produto: {proc.name} ({item_dto.quantity}x)",
                        )
                        self._sales._session.add(movement)

        # Fecha oportunidades de retorno abertas para os procedimentos comprados (TASK-028)
        if self._return_opportunities:
            procedure_ids = [it.procedure_id for it in dto.items]
            closed_count = self._return_opportunities.close_for_patient_and_procedures(
                dto.patient_id, procedure_ids, sale.id
            )
            sale._reactivations_converted = closed_count
        else:
            sale._reactivations_converted = 0

        # Gamificação Sprint 3: Clube VIP, Fidelidade e Motor de Indicação
        if self._loyalty and getattr(settings, "loyalty_enabled", True):
            patient = self._patients.get(dto.patient_id)
            if patient:
                # 1. Pontos acumulados pela paciente compradora
                earned = calculate_earned_points(
                    sale.gross_amount, getattr(settings, "loyalty_points_per_currency", Decimal("0.10"))
                )
                if earned > 0:
                    patient.loyalty_points += earned
                    patient.vip_tier = determine_vip_tier(patient.loyalty_points)
                    self._loyalty.add_transaction(
                        patient_id=patient.id,
                        sale_id=sale.id,
                        points=earned,
                        balance_after=patient.loyalty_points,
                        transaction_type=LoyaltyTransactionType.EARNED,
                        description=f"Pontos acumulados na venda de R$ {sale.gross_amount:.2f}",
                    )

                # 2. Bônus para quem indicou ("Traga uma Amiga")
                reward_pts = getattr(settings, "referral_reward_points", 50)
                if patient.referred_by_id and reward_pts > 0:
                    # Verifica se é a 1ª venda ativa desta paciente indicada
                    past_sales_count = self._sales.count_for_patient(patient.id)
                    # Note que a venda atual já foi inserida no repository mas ainda não comitada
                    if past_sales_count <= 1:
                        referrer = self._patients.get(patient.referred_by_id)
                        if referrer:
                            referrer.loyalty_points += reward_pts
                            referrer.vip_tier = determine_vip_tier(referrer.loyalty_points)
                            self._loyalty.add_transaction(
                                patient_id=referrer.id,
                                sale_id=sale.id,
                                points=reward_pts,
                                balance_after=referrer.loyalty_points,
                                transaction_type=LoyaltyTransactionType.BONUS,
                                description=f"Bônus de indicação: {patient.name} realizou seu primeiro procedimento!",
                            )

        self._sales.flush()
        return sale

    def get(self, sale_id: UUID) -> Sale:
        sale = self._sales.get(sale_id)
        if sale is None:
            raise SaleNotFoundError()
        return sale

    def cancel(self, sale_id: UUID, reason: str | None = None) -> Sale:
        """Cancela venda ativa e cancela sessões não concluídas (TASK-017)."""
        sale = self.get(sale_id)
        if sale.status != SaleStatus.ACTIVE:
            raise ValueError(f"Venda com status {sale.status} não pode ser cancelada.")
        sale.status = SaleStatus.CANCELLED
        if reason:
            sale.notes = f"{sale.notes or ''} [Cancelada: {reason}]".strip()
        for item in self.get_items(sale_id):
            sessions = self._sessions.list_for_sale_item(item.id)
            for s in sessions:
                if s.status in (
                    SessionStatus.PENDING,
                    SessionStatus.SCHEDULED,
                    SessionStatus.CONFIRMED,
                ):
                    s.status = SessionStatus.CANCELLED
        self._reverse_side_effects(sale)
        self._sales.flush()
        return sale

    def refund(self, sale_id: UUID, reason: str | None = None) -> Sale:
        """Estorna venda ativa e cancela sessões pendentes/agendadas (TASK-017)."""
        sale = self.get(sale_id)
        if sale.status != SaleStatus.ACTIVE:
            raise ValueError(f"Venda com status {sale.status} não pode ser estornada.")
        sale.status = SaleStatus.REFUNDED
        if reason:
            sale.notes = f"{sale.notes or ''} [Estornada: {reason}]".strip()
        for item in self.get_items(sale_id):
            sessions = self._sessions.list_for_sale_item(item.id)
            for s in sessions:
                if s.status in (
                    SessionStatus.PENDING,
                    SessionStatus.SCHEDULED,
                    SessionStatus.CONFIRMED,
                ):
                    s.status = SessionStatus.CANCELLED
        self._reverse_side_effects(sale)
        self._sales.flush()
        return sale

    def _reverse_side_effects(self, sale: Sale) -> None:
        """Desfaz o que a venda causou fora dela: pontos de fidelidade (inclusive
        o bônus de indicação), baixa de estoque de produto e oportunidades de
        retorno que ela fechou. Roda uma única vez: cancel/refund exigem ACTIVE."""
        # 1. Fidelidade — sem isso dá para "farmar" pontos vendendo e cancelando.
        if self._loyalty:
            for tx in self._loyalty.list_for_sale(sale.id):
                owner = self._patients.get(tx.patient_id)
                if owner is None or tx.points <= 0:
                    continue
                owner.loyalty_points = max(0, owner.loyalty_points - tx.points)
                owner.vip_tier = determine_vip_tier(owner.loyalty_points)
                self._loyalty.add_transaction(
                    patient_id=owner.id,
                    sale_id=sale.id,
                    points=-tx.points,
                    balance_after=owner.loyalty_points,
                    transaction_type=LoyaltyTransactionType.ADJUSTMENT,
                    description="Estorno de pontos: venda cancelada/estornada",
                )

        # 2. Estoque de produtos vendidos
        for item in self.get_items(sale.id):
            proc = self._procedures.get(item.procedure_id)
            if proc is None or proc.type != ProcedureType.PRODUCT:
                continue
            for ps in getattr(proc, "supplies", None) or []:
                supply = self._sales._session.get(Supply, ps.supply_id)
                if supply is None:
                    continue
                qty = ps.quantity * Decimal(item.quantity)
                supply.current_stock += qty
                self._sales._session.add(
                    SupplyMovement(
                        professional_id=sale.professional_id,
                        clinic_id=supply.clinic_id,
                        supply_id=supply.id,
                        movement_type=MovementType.ENTRY,
                        quantity=qty,
                        unit_price=supply.cost_price,
                        notes=f"Estorno de estoque: venda de {proc.name} cancelada/estornada",
                    )
                )

        # 3. Oportunidades de retorno que esta venda tinha fechado
        if self._return_opportunities:
            self._return_opportunities.reopen_resolved_by_sale(sale.id)

    def get_items(self, sale_id: UUID) -> list[SaleItem]:
        return self._sale_items.list_for_sale(sale_id)

    def get_sessions_for_items(self, item_ids: list[UUID]) -> list[SessionModel]:
        sessions: list[SessionModel] = []
        for item_id in item_ids:
            sessions.extend(self._sessions.list_for_sale_item(item_id))
        return sessions

    def simulate(self, dto: SaleSimulationInput) -> SaleSimulationOut:
        """A-10 / A-11: Simula precificação de procedimento sem persistir venda.
        Calcula lucro real unitário e alerta se a margem for negativa (I1-I7)."""
        proc = None
        if dto.procedure_id:
            proc = self._procedures.get(dto.procedure_id)
            if proc is None:
                raise ProcedureNotFoundForSaleError(dto.procedure_id)

        price = money(dto.price) if dto.price is not None else (proc.price if proc else money("0.00"))
        estimated_cost = (
            money(dto.estimated_cost)
            if dto.estimated_cost is not None
            else (proc.estimated_cost if proc else money("0.00"))
        )
        split_override = proc.split_override if proc else None

        settings = self._financial_settings_or_default()
        fee_rules = self._payment_fee_rules.list_for_method(dto.payment_method.value)

        line_item = CalcLineItem(
            unit_price=price,
            quantity=1,
            unit_cost_estimated=estimated_cost,
            session_costs=[estimated_cost],
            split_override=split_override,
        )

        params = SaleParams(
            discount_amount=money(dto.discount_amount),
            payment_method=CalcPaymentMethod(dto.payment_method.value),
            installments=dto.installments,
            split_clinic_percentage=settings.split_clinic_percentage,
            split_base=CalcSplitBase(settings.split_base.value),
            fee_payer=CalcFeePayer(settings.fee_payer.value),
            fee_rules=[
                CalcFeeRule(
                    installments_min=r.installments_min,
                    installments_max=r.installments_max,
                    fee_percentage=r.fee_percentage,
                    fixed_fee=r.fixed_fee,
                )
                for r in fee_rules
            ],
            anticipates_all=settings.anticipates_all,
            anticipation_rate_per_installment=settings.anticipation_rate_per_installment,
        )

        result: SaleCalculationResult = calculate_sale([line_item], params)

        is_negative = result.net_profit < Decimal("0.00")
        alert = None
        if is_negative:
            prejuizo = abs(result.net_profit)
            alert = (
                f"Atenção: Margem negativa ({(result.margin or Decimal('0')) * 100:.1f}%). Prejuízo de R$ {prejuizo:.2f} "
                "por atendimento (custo de insumos e taxas superam o valor cobrado)."
            )

        estimates, estimates_note = self._simulation_estimates(dto, proc, result)

        return SaleSimulationOut(
            price=price,
            estimated_cost=estimated_cost,
            discount_amount=money(dto.discount_amount),
            gross_amount=result.gross_amount,
            fee_rate=result.fee_rate,
            fee_amount=result.fee_amount,
            cost_provisioned=result.cost_provisioned,
            net_profit=result.net_profit,
            margin=result.margin,
            is_negative_margin=is_negative,
            negative_margin_alert=alert,
            tax_amount=estimates.tax_amount,
            hour_cost=estimates.hour_cost,
            duration_minutes=estimates.duration_minutes,
            duration_is_default=estimates.duration_is_default,
            time_cost=estimates.time_cost,
            profit_after_estimates=estimates.profit_after_estimates,
            estimates_note=estimates_note,
        )

    def _simulation_estimates(self, dto: SaleSimulationInput, proc, result: SaleCalculationResult):
        """Imposto e custo do tempo, só para o simulador. Não altera `result` nem a venda real."""
        settings = self._financial_settings_or_default()
        monthly_fixed = ZERO
        if self._fixed_expenses is not None:
            monthly_fixed = sum(
                (
                    monthly_equivalent(
                        FixedExpenseForDashboard(amount=e.amount, periodicity=e.periodicity.value)
                    )
                    for e in self._fixed_expenses.list_active()
                ),
                ZERO,
            )
        days = (
            [
                WorkDayHours(d.is_open, d.start_time, d.end_time, d.break_start, d.break_end)
                for d in self._work_days.list_all()
            ]
            if self._work_days is not None
            else []
        )
        estimates = estimate(
            gross=result.gross_amount,
            net_profit=result.net_profit,
            tax_rate_percent=Decimal(dto.tax_rate_percent) if dto.tax_rate_percent else None,
            monthly_fixed=monthly_fixed,
            days=days,
            duration_minutes=proc.duration_minutes if proc else None,
            default_duration_minutes=settings.slot_duration_minutes,
        )
        note = None
        if estimates.hour_cost is None:
            note = (
                "Defina seu horário de funcionamento (Agenda › Horários e folgas) para ver o "
                "custo do seu tempo."
            )
        elif monthly_fixed == ZERO:
            note = "Você não cadastrou despesas fixas, então o custo do seu tempo aparece como R$ 0,00."
        return estimates, note

    def _financial_settings_or_default(self):

        return FinancialSettingsService(
            self._financial_settings
        ).get_or_create_default()


def _snapshot_payload(
    result: SaleCalculationResult, settings, part_dates: list | None = None
) -> dict:
    """Auditoria — payload bruto do cálculo, para reconstituir 'por que
    esse número' sem depender da config atual (invariante I3)."""
    payments = [
        {
            "payment_method": p.payment_method.value,
            "installments": p.installments,
            "amount": str(p.amount),
            "fee_rate": str(p.fee_rate),
            "fee_amount": str(p.fee_amount),
            "expected_receipt_date": d.isoformat() if d else None,
        }
        for p, d in zip(result.payments, part_dates or [], strict=False)
    ]
    return {
        **({"payments": payments} if payments else {}),
        "split_clinic_percentage": str(settings.split_clinic_percentage),
        "split_base": settings.split_base.value,
        "fee_payer": settings.fee_payer.value,
        "fee_rate": str(result.fee_rate),
        "fee_amount": str(result.fee_amount),
        "fee_amount_charged_to_professional": str(
            result.fee_amount_charged_to_professional
        ),
        "cost_provisioned": str(result.cost_provisioned),
        "cost_realized": str(result.cost_realized),
        "anticipates_all": settings.anticipates_all,
    }
