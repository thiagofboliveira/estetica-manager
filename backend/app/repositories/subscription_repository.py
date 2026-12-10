from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.subscription import Subscription


class SubscriptionRepository:
    """Repositório de assinaturas do SaaS por clínica."""

    def __init__(self, session: Session, clinic_id: UUID | None = None) -> None:
        self._session = session
        self._clinic_id = clinic_id

    @staticmethod
    def _locked(stmt, for_update: bool):  # type: ignore[no-untyped-def]
        """`FOR UPDATE` + releitura do valor confirmado.

        Sem `populate_existing`, o identity map devolveria o objeto já
        carregado nesta sessão, com o valor de ANTES da espera pela trava, e
        o segundo checkout concorrente não veria a assinatura que o primeiro
        acabou de criar (cobrança em duplicidade)."""
        if not for_update:
            return stmt
        return stmt.with_for_update().execution_options(populate_existing=True)

    def get_by_clinic_id(
        self, clinic_id: UUID, *, for_update: bool = False
    ) -> Subscription | None:
        if self._clinic_id is not None and self._clinic_id != clinic_id:
            return None
        stmt = select(Subscription).where(Subscription.clinic_id == clinic_id)
        return self._session.scalars(self._locked(stmt, for_update)).one_or_none()

    def get_by_asaas_subscription_id(
        self, asaas_sub_id: str, *, for_update: bool = False
    ) -> Subscription | None:
        stmt = select(Subscription).where(
            Subscription.asaas_subscription_id == asaas_sub_id.strip()
        )
        if self._clinic_id is not None:
            stmt = stmt.where(Subscription.clinic_id == self._clinic_id)
        return self._session.scalars(self._locked(stmt, for_update)).one_or_none()

    def get_by_asaas_customer_id(
        self, customer_id: str, *, for_update: bool = False
    ) -> Subscription | None:
        stmt = select(Subscription).where(
            Subscription.asaas_customer_id == customer_id.strip()
        )
        if self._clinic_id is not None:
            stmt = stmt.where(Subscription.clinic_id == self._clinic_id)
        return self._session.scalars(self._locked(stmt, for_update)).one_or_none()

    def add(self, subscription: Subscription) -> Subscription:
        self._session.add(subscription)
        self._session.flush()
        return subscription

    def flush(self) -> None:
        self._session.flush()
