"""Serviço de Aplicação para Gestão de Billing, Assinaturas e Webhooks."""

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from app.core.asaas import AsaasClient
from app.domain.billing.coupons import (
    CouponValidationError,
    apply_coupon,
    consume_discounted_charge,
)
from app.domain.billing.pricing import (
    LUMINA_PRO_PLAN,
    TRIAL_DAYS_DEFAULT,
    BillingCycle,
    get_all_plans,
    get_cycle_pricing,
)
from app.domain.billing.subscription_state import resolve_subscription_state
from app.models.clinic import Clinic
from app.models.subscription import Subscription, SubscriptionStatus
from app.repositories.clinic import ClinicRepository
from app.repositories.coupon_repository import CouponRepository
from app.repositories.plan_repository import PlanRepository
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

# O checkout vende um único plano: é o preço dele que vai para o Asaas e é nele
# que a clínica fica quando o pagamento é confirmado. Clínica nova começa no
# plano padrão da tela de Planos (hoje o Essencial) só durante o teste.
CHECKOUT_PLAN_ID = LUMINA_PRO_PLAN.id

_REVERSAL_EVENTS = (
    "PAYMENT_REFUNDED",
    "PAYMENT_CHARGEBACK_REQUESTED",
    "PAYMENT_CHARGEBACK_DISPUTE",
)


def _payment_moment(payment_data: dict, fallback: datetime) -> datetime:
    """Quando o pagamento ocorreu, segundo o Asaas (`paymentDate`/`confirmedDate`).

    Usar a data do evento, e não "agora", torna o reenvio do mesmo webhook
    idempotente: a mesma data produz o mesmo período."""
    raw = payment_data.get("paymentDate") or payment_data.get("confirmedDate")
    if raw:
        try:
            return datetime.fromisoformat(str(raw)[:10]).replace(tzinfo=UTC)
        except ValueError:
            pass
    return fallback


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
        plan_repo: PlanRepository | None = None,
    ) -> None:
        self._sub_repo = subscription_repo
        self._plan_repo = plan_repo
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

    def _plan_for_new_subscription(self) -> str:
        """Plano marcado como padrão na tela de Planos do Super Admin.

        Sem repositório de planos (ex.: testes unitários), mantém o legado "pro".
        """
        if self._plan_repo is None:
            return "pro"
        default = self._plan_repo.get_default()
        return default.id if default else "pro"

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
            plan_id=self._plan_for_new_subscription(),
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
        clinic = self._clinic_repo.get_by_id(clinic_id)
        is_free_pass = clinic is not None and clinic.free_pass is True
        # Mesma regra das telas do Super Admin e do paywall (fonte única).
        state = resolve_subscription_state(
            free_pass=is_free_pass,
            status=_enum_str(sub.status),
            trial_ends_at=sub.trial_ends_at,
            current_period_end=sub.current_period_end,
            now=now,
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
            is_trial_active=state.is_trial_active,
            is_subscription_active=state.has_access,
            is_free_pass=is_free_pass,
            display_status=state.code,
            current_period_start=sub.current_period_start,
            current_period_end=sub.current_period_end,
            access_until=state.grace_ends_at,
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
                duration_charges=coupon.duration_charges,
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

        sub = self.get_or_create_subscription(clinic_id)
        if sub.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.ACTIVE.value):
            raise ValueError("A clínica já possui uma assinatura ativa.")

        # Idempotência: um segundo clique/retry com o MESMO pedido (ciclo e forma
        # de pagamento, sem cupom) devolve a assinatura pendente em vez de criar
        # outra no Asaas. Pedido diferente segue adiante: a pendente anterior é
        # cancelada antes da nova (ver _checkout_with_asaas).
        if (
            sub.asaas_subscription_id
            and sub.status not in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value)
            and _enum_str(sub.cycle) == _enum_str(payload.cycle)
            and _enum_str(sub.payment_method) == _enum_str(payload.billing_type)
            and not payload.coupon_code
        ):
            if not sub.invoice_url:
                # Retry de quem ficou sem link: tenta buscar a cobrança de novo.
                sub.invoice_url = self._payment_link({"id": sub.asaas_subscription_id})
                self._sub_repo.flush()
            status_str = (
                sub.status.value if hasattr(sub.status, "value") else str(sub.status)
            )
            return CheckoutOut(
                subscription_id=str(sub.id),
                status=status_str,
                amount=str(sub.amount),
                cycle=payload.cycle,
                invoice_url=sub.invoice_url,
                pix_qrcode_payload=sub.pix_qrcode_payload,
                first_due_date=sub.trial_ends_at.date().isoformat(),
                is_trial_included=datetime.now(UTC) < sub.trial_ends_at,
            )

        pricing = get_cycle_pricing(payload.cycle, CHECKOUT_PLAN_ID)
        final_amount = pricing.total_amount
        coupon_id = None
        discounted_charges: int | None = None

        if payload.coupon_code:
            coupon = self._coupon_repo.get_by_code(payload.coupon_code)
            if coupon:
                val_res = self.validate_coupon(payload.coupon_code, payload.cycle)
                if val_res.is_valid:
                    # Reserva atômica: falha se esgotou entre a validação e agora.
                    if not self._coupon_repo.increment_redemption(coupon.id):
                        raise ValueError("Este cupom atingiu o limite de usos.")
                    final_amount = Decimal(val_res.final_amount)
                    coupon_id = coupon.id
                    discounted_charges = coupon.duration_charges

        try:
            return self._checkout_with_asaas(
                clinic, sub, user_email, user_name, payload, final_amount, coupon_id,
                discounted_charges,
            )
        except Exception:
            # Não queima o cupom se a cobrança não saiu.
            if coupon_id is not None:
                self._coupon_repo.release_redemption(coupon_id)
            raise

    def _checkout_with_asaas(
        self,
        clinic: Clinic,
        sub: Subscription,
        user_email: str,
        user_name: str,
        payload: CheckoutIn,
        final_amount: Decimal,
        coupon_id: UUID | None,
        discounted_charges: int | None = None,
    ) -> CheckoutOut:
        # Determina a data do primeiro vencimento:
        # Se ainda está em trial, preserva os dias grátis restantes!
        now = datetime.now(UTC)
        is_trial_active = now < sub.trial_ends_at
        paid_until = sub.current_period_end
        if is_trial_active:
            first_due_date = sub.trial_ends_at.date()
        elif paid_until is not None and paid_until > now:
            # Quem cancelou e volta antes do fim do período já pago não paga duas
            # vezes o mesmo mês: a nova recorrência começa quando o período acaba.
            first_due_date = paid_until.date()
        else:
            # Vence amanhã se o trial já acabou
            first_due_date = (now + timedelta(days=1)).date()

        # 1. Cria ou recupera cliente no Asaas
        customer_doc = payload.document or clinic.document
        customer_phone = payload.phone or clinic.phone
        asaas_customer_id = self._asaas.create_or_get_customer(
            name=clinic.name or user_name,
            email=user_email,
            cpf_cnpj=customer_doc,
            phone=customer_phone,
        )

        # 2. A assinatura pendente anterior (troca de ciclo / duplo clique) precisa
        #    ser cancelada, senão a cliente é cobrada em duplicidade. Mas só DEPOIS
        #    de gravarmos o id da nova: o Asaas avisa o cancelamento por webhook na
        #    hora, e se ele chegasse antes do commit acharia esta linha ainda com o
        #    id antigo e a marcaria como CANCELED (aconteceu no 1º teste em produção).
        superseded_id = sub.asaas_subscription_id

        # 3. Cria a assinatura no Asaas
        description = f"{LUMINA_PRO_PLAN.name} — Plano {payload.cycle.value}"
        asaas_sub = self._asaas.create_subscription(
            customer_id=asaas_customer_id,
            value=final_amount,
            cycle=payload.cycle,
            next_due_date=first_due_date,
            billing_type=payload.billing_type,
            description=description,
        )

        # 4. Atualiza registro local
        sub.cycle = payload.cycle
        sub.amount = final_amount
        sub.asaas_customer_id = asaas_customer_id
        sub.asaas_subscription_id = asaas_sub.get("id")
        sub.coupon_id = coupon_id
        sub.discounted_charges_left = discounted_charges
        sub.payment_method = payload.billing_type
        sub.invoice_url = self._payment_link(asaas_sub)
        self._sub_repo.flush()
        if superseded_id and superseded_id != sub.asaas_subscription_id:
            self._sub_repo.run_after_commit(lambda: self._cancel_superseded(superseded_id))

        status_str = sub.status.value if hasattr(sub.status, "value") else str(sub.status)
        return CheckoutOut(
            subscription_id=str(sub.id),
            status=status_str,
            amount=str(final_amount),
            cycle=payload.cycle,
            invoice_url=sub.invoice_url,
            pix_qrcode_payload=sub.pix_qrcode_payload,
            first_due_date=first_due_date.isoformat(),
            # "Não paga hoje": teste grátis ou período já pago ainda em curso.
            is_trial_included=first_due_date > now.date() + timedelta(days=1),
        )

    def _cancel_superseded(self, asaas_subscription_id: str) -> None:
        """Cancela no Asaas a assinatura que o checkout acabou de substituir."""
        try:
            self._asaas.cancel_subscription(asaas_subscription_id)
        except Exception:
            # A nova já está salva: não derruba a resposta, mas deixa rastro,
            # porque a antiga pendente ainda pode gerar cobrança em duplicidade.
            logger.exception(
                "Não consegui cancelar a assinatura anterior %s no Asaas; cancelar à mão",
                asaas_subscription_id,
            )

    def _end_discount_if_due(self, sub: Subscription) -> None:
        """Cupom com duração: baixa uma cobrança paga e, na última, volta ao preço cheio."""
        left, ended = consume_discounted_charge(sub.discounted_charges_left)
        if left == sub.discounted_charges_left:
            return
        sub.discounted_charges_left = left
        if not ended:
            return
        full_price = get_cycle_pricing(BillingCycle(_enum_str(sub.cycle)), CHECKOUT_PLAN_ID).total_amount
        sub.amount = full_price
        asaas_id = sub.asaas_subscription_id
        if asaas_id and sub.status not in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value):
            self._sub_repo.run_after_commit(lambda: self._restore_full_price(asaas_id, full_price))
        logger.info("Desconto da assinatura %s acabou; volta a R$ %s", sub.id, full_price)

    def _restore_full_price(self, asaas_subscription_id: str, full_price: Decimal) -> None:
        try:
            self._asaas.update_subscription_value(asaas_subscription_id, full_price)
        except Exception:
            # A cliente não é cobrada a mais (segue no valor com desconto), mas
            # perdemos receita: precisa de ajuste manual no Asaas.
            logger.exception(
                "Não consegui voltar a assinatura %s ao preço cheio (R$ %s) no Asaas; ajustar à mão",
                asaas_subscription_id,
                full_price,
            )

    def _payment_link(self, asaas_sub: dict) -> str | None:
        """Link da página de pagamento do Asaas (cartão, Pix ou boleto).

        O Asaas não devolve `invoiceUrl` ao criar a assinatura: o link mora na
        primeira cobrança. Sem ele a cliente vê "sucesso" e não tem onde pagar.
        O cartão é digitado na página do Asaas — nunca passa por aqui."""
        if asaas_sub.get("invoiceUrl"):
            return str(asaas_sub["invoiceUrl"])
        sub_id = asaas_sub.get("id")
        if not sub_id:
            return None
        try:
            payments = self._asaas.get_subscription_payments(sub_id)
        except Exception:
            logger.exception("Não consegui buscar a primeira cobrança no Asaas")
            return None
        for payment in payments:
            if payment.get("invoiceUrl"):
                return str(payment["invoiceUrl"])
        return None

    def cancel(self, clinic_id: UUID) -> SubscriptionStatusOut:
        """Cancela a recorrência a pedido da cliente.

        Em trial (checkout feito, ainda sem pagar) só desfaz a assinatura no
        Asaas e mantém o trial. Com assinatura ativa, marca CANCELED e o acesso
        segue até o fim do período já pago."""
        sub = self.get_or_create_subscription(clinic_id)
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
            sub = self._sub_repo.get_by_asaas_subscription_id(str(asaas_sub_id))
        # Só cai para o cliente quando o evento não traz assinatura. Com id
        # conhecido mas sem correspondência (ex.: assinatura anterior que nós
        # mesmos cancelamos na troca de ciclo), mexer na atual seria errado.
        if not sub and not asaas_sub_id and customer_id:
            sub = self._sub_repo.get_by_asaas_customer_id(str(customer_id))

        if not sub:
            logger.warning("Assinatura não encontrada para webhook Asaas: sub=%s, cus=%s", asaas_sub_id, customer_id)
            return

        now = datetime.now(UTC)

        if event in ("PAYMENT_CONFIRMED", "PAYMENT_RECEIVED"):
            payment_id = payment_data.get("id")
            if payment_id and sub.last_payment_id == str(payment_id):
                # Reentrega do mesmo pagamento (CONFIRMED e RECEIVED chegam
                # para a mesma cobrança): não estende o período de novo.
                logger.info("Webhook duplicado ignorado: pagamento %s", payment_id)
                return
            if payment_id:
                sub.last_payment_id = str(payment_id)
            self._end_discount_if_due(sub)
            # Pagou o preço do plano vendido no checkout: fica nesse plano, mesmo
            # tendo começado o teste no plano padrão (Essencial).
            if sub.plan_id != CHECKOUT_PLAN_ID:
                logger.info(
                    "Assinatura %s paga: plano %s -> %s", sub.id, sub.plan_id, CHECKOUT_PLAN_ID
                )
                sub.plan_id = CHECKOUT_PLAN_ID
            paid_at = _payment_moment(payment_data, now)
            months_to_add = 1
            if sub.cycle in (BillingCycle.QUARTERLY, BillingCycle.QUARTERLY.value):
                months_to_add = 3
            elif sub.cycle in (BillingCycle.YEARLY, BillingCycle.YEARLY.value):
                months_to_add = 12
            # Aproximação mensal de 30 dias
            sub.current_period_start = paid_at
            sub.current_period_end = paid_at + timedelta(days=30 * months_to_add)
            # Pagamento de quem já cancelou honra o período, mas não reativa.
            if sub.status not in (SubscriptionStatus.CANCELED, SubscriptionStatus.CANCELED.value):
                sub.status = SubscriptionStatus.ACTIVE.value
            if payment_data.get("invoiceUrl"):
                sub.invoice_url = payment_data["invoiceUrl"]
            logger.info("Assinatura %s paga; período até %s", sub.id, sub.current_period_end)

        elif event == "PAYMENT_CREATED":
            # A assinatura não devolve a primeira cobrança na criação; o Asaas
            # avisa por este evento. Guardamos o link para a cliente poder pagar.
            if payment_data.get("invoiceUrl") and sub.status not in (
                SubscriptionStatus.CANCELED,
                SubscriptionStatus.CANCELED.value,
            ):
                sub.invoice_url = payment_data["invoiceUrl"]
                logger.info("Link de pagamento atualizado na assinatura %s", sub.id)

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
