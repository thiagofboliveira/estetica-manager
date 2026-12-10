"""Serviço de Aplicação para Gestão de Billing, Assinaturas e Webhooks."""

import calendar
import logging
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from app.core.asaas import AsaasClient
from app.domain.billing.coupons import (
    CouponValidationError,
    apply_coupon,
)
from app.domain.billing.pricing import (
    TRIAL_DAYS_DEFAULT,
    BillingCycle,
    get_all_plans,
    get_cycle_pricing,
)
from app.models.clinic import Clinic
from app.models.subscription import Subscription, SubscriptionStatus
from app.repositories.clinic import ClinicRepository
from app.repositories.coupon_repository import CouponRepository
from app.repositories.subscription_repository import SubscriptionRepository
from app.schemas.billing import (
    CheckoutIn,
    CheckoutOut,
    CouponValidateOut,
    PlanCycleOut,
    PlanOut,
    SubscriptionStatusOut,
)

logger = logging.getLogger(__name__)

PAST_DUE_GRACE_DAYS = 2
_REVERSAL_EVENTS = (
    "PAYMENT_REFUNDED",
    "PAYMENT_CHARGEBACK_REQUESTED",
    "PAYMENT_CHARGEBACK_DISPUTE",
)


def _period_start(payment_data: dict, fallback: datetime) -> datetime:
    """Início do período que a cobrança paga, segundo o Asaas.

    É o vencimento (`dueDate`), não o dia em que ela pagou: a recorrência do
    Asaas cobra de novo no vencimento + ciclo. Pagar no trial uma cobrança que
    vence em 09/01 cobre 09/01 a 09/02; contar da data do pagamento tirava o
    resto do trial e encerrava o período antes da próxima cobrança. Na falta
    do vencimento, a confirmação (no cartão, `paymentDate` é a liquidação,
    ~30 dias depois). Data do evento, e não "agora": reenvio é idempotente."""
    for key in ("dueDate", "confirmedDate", "paymentDate"):
        raw = payment_data.get(key)
        if raw:
            try:
                return datetime.fromisoformat(str(raw)[:10]).replace(tzinfo=UTC)
            except ValueError:
                continue
    return fallback


def _add_months(moment: datetime, months: int) -> datetime:
    """Meses de calendário (31/01 + 1 mês = 28/02), como o ciclo do Asaas."""
    month_index = moment.month - 1 + months
    year, month = moment.year + month_index // 12, month_index % 12 + 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def _enum_str(value: object) -> str | None:
    """Enum ou string vinda do banco → valor comparável."""
    if value is None:
        return None
    return str(getattr(value, "value", value))


class CheckoutConflictError(Exception):
    """Já existe uma assinatura em andamento incompatível com o pedido."""


class BillingService:
    def __init__(
        self,
        subscription_repo: SubscriptionRepository,
        coupon_repo: CouponRepository,
        clinic_repo: ClinicRepository,
        asaas_client: AsaasClient | None = None,
    ) -> None:
        self._sub_repo = subscription_repo
        self._coupon_repo = coupon_repo
        self._clinic_repo = clinic_repo
        self._asaas = asaas_client or AsaasClient()

    @staticmethod
    def get_plans() -> list[PlanOut]:
        """Retorna todos os planos e ciclos de precificação centralizados."""
        plans = get_all_plans()
        result = []
        for p in plans:
            cycles_out = [
                PlanCycleOut(
                    cycle=cp.cycle,
                    months=cp.months,
                    monthly_equivalent=str(cp.monthly_equivalent),
                    total_amount=str(cp.total_amount),
                    savings_percentage=str(cp.savings_percentage),
                    badge=cp.badge,
                    is_featured=cp.is_featured,
                )
                for cp in p.cycles.values()
            ]
            result.append(
                PlanOut(
                    id=p.id,
                    name=p.name,
                    description=p.description,
                    trial_days=p.trial_days,
                    is_launch_promo=p.is_launch_promo,
                    promo_headline=p.promo_headline,
                    promo_badge=p.promo_badge,
                    features=list(p.features),
                    cycles=cycles_out,
                )
            )
        return result

    def get_or_create_subscription(self, clinic_id: UUID) -> Subscription:
        """Garante que a clínica possua uma assinatura/trial ativa."""
        sub = self._sub_repo.get_by_clinic_id(clinic_id)
        if sub:
            # Atualiza status se o trial já passou
            now = datetime.now(UTC)
            if sub.status in (SubscriptionStatus.TRIALING, SubscriptionStatus.TRIALING.value) and now > sub.trial_ends_at:
                sub.status = SubscriptionStatus.EXPIRED.value
                self._sub_repo.flush()
            return sub

        clinic = self._clinic_repo.get_by_id(clinic_id)
        now = datetime.now(UTC)
        trial_start = clinic.created_at if clinic and clinic.created_at else now
        trial_end = trial_start + timedelta(days=TRIAL_DAYS_DEFAULT)
        status = SubscriptionStatus.TRIALING if now <= trial_end else SubscriptionStatus.EXPIRED

        sub = Subscription(
            id=uuid4(),
            clinic_id=clinic_id,
            plan_id="pro",
            cycle=BillingCycle.MONTHLY,
            status=status,
            amount=Decimal("80.00"),
            trial_started_at=trial_start,
            trial_ends_at=trial_end,
        )
        return self._sub_repo.add(sub)

    def get_status(self, clinic_id: UUID) -> SubscriptionStatusOut:
        """Retorna o estado da assinatura da clínica para a UI e guards."""
        sub = self.get_or_create_subscription(clinic_id)
        now = datetime.now(UTC)

        days_left = max(0, (sub.trial_ends_at - now).days)
        is_trial_active = (
            sub.status in (SubscriptionStatus.TRIALING, SubscriptionStatus.TRIALING.value)
            and now <= sub.trial_ends_at
        )
        # Cancelou, mas já pagou o período: o acesso vai até o fim dele.
        has_paid_period_left = (
            sub.status in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value)
            and sub.current_period_end is not None
            and now <= sub.current_period_end
        )
        # Inadimplente recente: 2 dias de tolerância a partir do vencimento.
        grace_base = sub.current_period_end or sub.trial_ends_at
        in_grace = (
            sub.status in (SubscriptionStatus.PAST_DUE, SubscriptionStatus.PAST_DUE.value)
            and now <= grace_base + timedelta(days=PAST_DUE_GRACE_DAYS)
        )
        is_subscription_active = (
            sub.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.ACTIVE.value)
            or is_trial_active
            or has_paid_period_left
            or in_grace
        )

        status_str = sub.status.value if hasattr(sub.status, "value") else str(sub.status)
        cycle_val = sub.cycle if isinstance(sub.cycle, BillingCycle) else BillingCycle(str(sub.cycle))

        return SubscriptionStatusOut(
            status=status_str,
            plan_id=sub.plan_id,
            cycle=cycle_val,
            amount=str(sub.amount),
            trial_started_at=sub.trial_started_at,
            trial_ends_at=sub.trial_ends_at,
            days_left_in_trial=days_left,
            is_trial_active=is_trial_active,
            is_subscription_active=is_subscription_active,
            current_period_start=sub.current_period_start,
            current_period_end=sub.current_period_end,
            invoice_url=sub.invoice_url,
        )

    def validate_coupon(self, code: str, cycle: BillingCycle) -> CouponValidateOut:
        """Valida se o cupom existe e é elegível para o ciclo solicitado."""
        cycle_pricing = get_cycle_pricing(cycle)
        coupon = self._coupon_repo.get_by_code(code)
        if not coupon:
            return CouponValidateOut(
                is_valid=False,
                code=code.upper(),
                original_amount=str(cycle_pricing.total_amount),
                discount_amount="0.00",
                final_amount=str(cycle_pricing.total_amount),
                savings_percentage="0.00",
                message="Cupom não encontrado.",
            )

        allowed = None
        if coupon.allowed_cycles:
            allowed = tuple(
                BillingCycle(c.strip())
                for c in coupon.allowed_cycles.split(",")
                if c.strip() in BillingCycle._value2member_map_
            )

        try:
            evaluation = apply_coupon(
                code=coupon.code,
                discount_type=coupon.discount_type,
                discount_value=coupon.discount_value,
                base_amount=cycle_pricing.total_amount,
                cycle=cycle,
                is_active=coupon.is_active,
                valid_from=coupon.valid_from,
                valid_until=coupon.valid_until,
                max_redemptions=coupon.max_redemptions,
                times_redeemed=coupon.times_redeemed,
                allowed_cycles=allowed,
            )
            discount_type_str = (
                evaluation.discount_type.value
                if hasattr(evaluation.discount_type, "value")
                else str(evaluation.discount_type)
            )
            return CouponValidateOut(
                is_valid=True,
                code=evaluation.code,
                discount_type=discount_type_str,
                original_amount=str(evaluation.original_amount),
                discount_amount=str(evaluation.discount_amount),
                final_amount=str(evaluation.final_amount),
                savings_percentage=str(evaluation.savings_percentage),
                message="Cupom aplicado com sucesso!",
            )
        except CouponValidationError as err:
            return CouponValidateOut(
                is_valid=False,
                code=code.upper(),
                original_amount=str(cycle_pricing.total_amount),
                discount_amount="0.00",
                final_amount=str(cycle_pricing.total_amount),
                savings_percentage="0.00",
                message=str(err),
            )

    @staticmethod
    def _first_due_date(sub: Subscription, now: datetime) -> date:
        """A primeira cobrança nunca cai dentro de período já coberto.

        Cobre o trial restante e o período já pago de quem cancelou e assina
        de novo; antes, essa cliente pagava duas vezes o mesmo mês."""
        candidates = [(now + timedelta(days=1)).date()]
        if now < sub.trial_ends_at:
            candidates.append(sub.trial_ends_at.date())
        if sub.current_period_end is not None and sub.current_period_end > now:
            candidates.append(sub.current_period_end.date())
        return max(candidates)

    def checkout(
        self,
        clinic_id: UUID,
        user_email: str,
        user_name: str,
        payload: CheckoutIn,
    ) -> CheckoutOut:
        """Processa a intenção de contratação, integrando com o Asaas."""
        clinic = self._clinic_repo.get_by_id(clinic_id)
        if not clinic:
            raise LookupError("Clínica não encontrada")

        self.get_or_create_subscription(clinic_id)  # garante a linha
        # Trava a linha até o commit: dois checkouts simultâneos da mesma
        # clínica serializam aqui, e o segundo enxerga a assinatura criada pelo
        # primeiro em vez de criar outra no Asaas (cobrança em duplicidade).
        sub = self._sub_repo.get_by_clinic_id(clinic_id, for_update=True)
        if sub is None:
            raise LookupError("Assinatura não encontrada")
        if sub.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.ACTIVE.value):
            raise ValueError("A clínica já possui uma assinatura ativa.")

        coupon = (
            self._coupon_repo.get_by_code(payload.coupon_code)
            if payload.coupon_code
            else None
        )
        if payload.coupon_code and coupon is None:
            raise ValueError("Cupom não encontrado.")
        requested_coupon_id = coupon.id if coupon else None

        # Idempotência: um segundo clique/retry com o MESMO pedido (ciclo, forma
        # de pagamento e cupom) devolve a assinatura pendente em vez de criar
        # outra. O cupom entra na comparação ANTES da validação: o resgate já
        # feito por este pedido pode ter sido o último disponível.
        if (
            sub.asaas_subscription_id
            and sub.status not in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value)
            and _enum_str(sub.cycle) == _enum_str(payload.cycle)
            and _enum_str(sub.payment_method) == _enum_str(payload.billing_type)
            and sub.coupon_id == requested_coupon_id
        ):
            now = datetime.now(UTC)
            return CheckoutOut(
                subscription_id=str(sub.id),
                status=_enum_str(sub.status) or "",
                amount=str(sub.amount),
                cycle=payload.cycle,
                invoice_url=sub.invoice_url,
                pix_qrcode_payload=sub.pix_qrcode_payload,
                first_due_date=self._first_due_date(sub, now).isoformat(),
                is_trial_included=now < sub.trial_ends_at,
            )

        pricing = get_cycle_pricing(payload.cycle)
        final_amount = pricing.total_amount
        coupon_id = None

        if coupon is not None:
            val_res = self.validate_coupon(coupon.code, payload.cycle)
            # Cupom recusado não vira preço cheio em silêncio: ela espera o
            # desconto que digitou.
            if not val_res.is_valid:
                raise ValueError(val_res.message or "Cupom inválido.")
            # Reserva atômica: falha se esgotou entre a validação e agora.
            if not self._coupon_repo.increment_redemption(coupon.id):
                raise ValueError("Este cupom atingiu o limite de usos.")
            final_amount = Decimal(val_res.final_amount)
            coupon_id = coupon.id

        try:
            return self._checkout_with_asaas(
                clinic, sub, user_email, user_name, payload, final_amount, coupon_id
            )
        except Exception:
            # Não queima o cupom se a cobrança não saiu.
            if coupon_id is not None:
                self._coupon_repo.release_redemption(coupon_id)
            raise

    def _cancel_other_recurrences(
        self, reference: str, keep: str, previous: str | None
    ) -> None:
        """Deixa uma recorrência só no Asaas para esta assinatura.

        Órfãs (criadas lá e nunca gravadas aqui: timeout, rollback) primeiro;
        a anterior por último, para que uma falha no meio a deixe intacta e o
        retry continue seguro."""
        for other in self._asaas.list_active_subscriptions(reference):
            other_id = other.get("id")
            if other_id and other_id not in (keep, previous):
                logger.warning("Cancelando assinatura órfã %s (ref %s)", other_id, reference)
                self._asaas.cancel_subscription(other_id)
        if previous and previous != keep:
            self._asaas.cancel_subscription(previous)

    def _checkout_with_asaas(
        self,
        clinic: Clinic,
        sub: Subscription,
        user_email: str,
        user_name: str,
        payload: CheckoutIn,
        final_amount: Decimal,
        coupon_id: UUID | None,
    ) -> CheckoutOut:
        now = datetime.now(UTC)
        is_trial_active = now < sub.trial_ends_at
        first_due_date = self._first_due_date(sub, now)

        # 1. Cria ou recupera cliente no Asaas
        customer_doc = payload.document or clinic.document
        customer_phone = payload.phone or clinic.phone
        asaas_customer_id = self._asaas.create_or_get_customer(
            name=clinic.name or user_name,
            email=user_email,
            cpf_cnpj=customer_doc,
            phone=customer_phone,
        )

        # 2. Cria a nova ANTES de cancelar a anterior: se a criação falha, a
        #    anterior segue válida (o retry idempotente não devolve uma
        #    assinatura morta). O externalReference marca a recorrência como
        #    desta assinatura, para acharmos órfãs depois.
        reference = str(sub.id)
        description = f"Lumina Pro — Plano {payload.cycle.value}"
        asaas_sub = self._asaas.create_subscription(
            customer_id=asaas_customer_id,
            value=final_amount,
            cycle=payload.cycle,
            next_due_date=first_due_date,
            billing_type=payload.billing_type,
            description=description,
            external_reference=reference,
        )
        new_id = asaas_sub.get("id")
        if not new_id:
            raise RuntimeError("Asaas não devolveu o id da assinatura")

        # 3. Cancela a anterior e órfãs. Se não der para garantir uma
        #    recorrência só, desfaz a nova e falha: cobrar em dobro é pior.
        try:
            self._cancel_other_recurrences(
                reference, keep=new_id, previous=sub.asaas_subscription_id
            )
        except Exception:
            try:
                self._asaas.cancel_subscription(new_id)
            except Exception:
                logger.exception(
                    "ALERTA: assinatura %s criada no Asaas e não desfeita (ref %s)",
                    new_id,
                    reference,
                )
            raise

        # 4. Atualiza registro local
        sub.cycle = payload.cycle
        sub.amount = final_amount
        sub.asaas_customer_id = asaas_customer_id
        sub.asaas_subscription_id = new_id
        sub.coupon_id = coupon_id
        sub.payment_method = payload.billing_type
        sub.invoice_url = asaas_sub.get("invoiceUrl")
        # Reassinatura de quem tinha cancelado: a recorrência voltou a existir,
        # então o status não pode seguir CANCELED, ou o cancelamento retornaria
        # cedo e ela seria cobrada sem conseguir parar.
        if sub.status in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value):
            paid_left = sub.current_period_end is not None and sub.current_period_end > now
            if paid_left:
                sub.status = SubscriptionStatus.ACTIVE.value
            elif is_trial_active:
                sub.status = SubscriptionStatus.TRIALING.value
            else:
                sub.status = SubscriptionStatus.EXPIRED.value
        self._sub_repo.flush()

        return CheckoutOut(
            subscription_id=str(sub.id),
            status=_enum_str(sub.status) or "",
            amount=str(final_amount),
            cycle=payload.cycle,
            invoice_url=sub.invoice_url,
            pix_qrcode_payload=sub.pix_qrcode_payload,
            first_due_date=first_due_date.isoformat(),
            is_trial_included=is_trial_active,
        )

    def cancel(self, clinic_id: UUID) -> SubscriptionStatusOut:
        """Cancela a recorrência a pedido da cliente.

        Em trial (checkout feito, ainda sem pagar) só desfaz a assinatura no
        Asaas e mantém o trial. Com assinatura ativa, marca CANCELED e o acesso
        segue até o fim do período já pago."""
        self.get_or_create_subscription(clinic_id)
        sub = self._sub_repo.get_by_clinic_id(clinic_id, for_update=True)
        if sub is None:
            raise ValueError("Não há assinatura para cancelar.")
        if sub.status in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value):
            return self.get_status(clinic_id)
        if not sub.asaas_subscription_id:
            raise ValueError("Não há assinatura para cancelar.")

        self._asaas.cancel_subscription(sub.asaas_subscription_id)
        was_active = sub.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.ACTIVE.value)
        if was_active:
            sub.status = SubscriptionStatus.CANCELED.value
        else:
            sub.asaas_subscription_id = None
        self._sub_repo.flush()
        return self.get_status(clinic_id)

    def handle_asaas_webhook(self, event: str, payment_data: dict) -> None:
        """Processa eventos de liquidação e cancelamento recebidos do Asaas."""
        logger.info("Processando webhook Asaas: evento=%s", event)
        asaas_sub_id = payment_data.get("subscription")
        customer_id = payment_data.get("customer")

        sub = None
        if asaas_sub_id:
            sub = self._sub_repo.get_by_asaas_subscription_id(
                str(asaas_sub_id), for_update=True
            )
        # Só cai para o cliente quando o evento não traz assinatura. Com id
        # conhecido mas sem correspondência (ex.: assinatura anterior que nós
        # mesmos cancelamos na troca de ciclo), mexer na atual seria errado.
        if not sub and not asaas_sub_id and customer_id:
            sub = self._sub_repo.get_by_asaas_customer_id(str(customer_id), for_update=True)

        if not sub:
            logger.warning("Assinatura não encontrada para webhook Asaas: sub=%s, cus=%s", asaas_sub_id, customer_id)
            return

        now = datetime.now(UTC)

        if event == "PAYMENT_CREATED":
            # O Asaas não devolve o link da fatura ao criar a assinatura: a
            # cobrança nasce depois e só este evento traz o `invoiceUrl`.
            # Só guarda o link; status e período dependem de pagamento.
            if payment_data.get("invoiceUrl"):
                sub.invoice_url = payment_data["invoiceUrl"]
                self._sub_repo.flush()
            return

        if event in ("PAYMENT_CONFIRMED", "PAYMENT_RECEIVED"):
            payment_id = payment_data.get("id")
            if payment_id and sub.last_payment_id == str(payment_id):
                # Reentrega do mesmo pagamento (CONFIRMED e RECEIVED chegam
                # para a mesma cobrança): não estende o período de novo.
                logger.info("Webhook duplicado ignorado: pagamento %s", payment_id)
                return
            if payment_id:
                sub.last_payment_id = str(payment_id)
            paid_at = _period_start(payment_data, now)
            months_to_add = 1
            if sub.cycle in (BillingCycle.QUARTERLY, BillingCycle.QUARTERLY.value):
                months_to_add = 3
            elif sub.cycle in (BillingCycle.YEARLY, BillingCycle.YEARLY.value):
                months_to_add = 12
            # O período nunca recua: o PAYMENT_RECEIVED do cartão chega ~30
            # dias depois, quando a cobrança seguinte já estendeu o período.
            new_end = _add_months(paid_at, months_to_add)
            if sub.current_period_end is None or new_end > sub.current_period_end:
                sub.current_period_start = paid_at
                sub.current_period_end = new_end
            # Pagamento de quem já cancelou honra o período, mas não reativa.
            if sub.status not in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value):
                sub.status = SubscriptionStatus.ACTIVE.value
            if payment_data.get("invoiceUrl"):
                sub.invoice_url = payment_data["invoiceUrl"]
            logger.info("Assinatura %s paga; período até %s", sub.id, sub.current_period_end)

        elif event == "PAYMENT_OVERDUE":
            # Evento atrasado/fora de ordem: se já há período pago vigente, esta
            # cobrança vencida é antiga e não pode rebaixar quem pagou depois.
            period_end = sub.current_period_end
            if sub.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.ACTIVE.value) and (
                period_end is not None and period_end > now
            ):
                logger.info("PAYMENT_OVERDUE ignorado (período pago vigente): %s", sub.id)
            elif sub.status not in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value):
                sub.status = SubscriptionStatus.PAST_DUE.value
                logger.info("Assinatura %s marcada como PAST_DUE", sub.id)

        elif event == "SUBSCRIPTION_DELETED":
            sub.status = SubscriptionStatus.CANCELED.value
            logger.info("Assinatura %s cancelada", sub.id)

        elif event in _REVERSAL_EVENTS:
            # Dinheiro devolvido ou contestado: sem período pago a honrar e sem
            # novas cobranças (best-effort: o webhook não pode falhar por isso).
            sub.status = SubscriptionStatus.CANCELED.value
            sub.current_period_end = now
            if sub.asaas_subscription_id:
                try:
                    self._asaas.cancel_subscription(sub.asaas_subscription_id)
                except Exception:
                    logger.exception("Falha ao cancelar assinatura %s após %s", sub.id, event)
            logger.warning("Assinatura %s encerrada por %s", sub.id, event)

        else:
            # Inclui PAYMENT_DELETED (cobrança removida, p.ex. ao cancelarmos): sem efeito.
            logger.info("Evento Asaas sem ação: %s", event)

        self._sub_repo.flush()
