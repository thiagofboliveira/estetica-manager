from datetime import date
from uuid import UUID

from sqlalchemy import exists

from app.models.sale import Sale, SaleStatus
from app.repositories.base import TenantRepository


class SaleRepository(TenantRepository[Sale]):
    model = Sale

    def find_by_idempotency_key(self, key: str) -> Sale | None:
        stmt = self._scoped().where(Sale.idempotency_key == key)
        return self._session.scalars(stmt).one_or_none()

    def list_in_period(self, date_from: date, date_to: date) -> list[Sale]:
        """Vendas ACTIVE com sold_at no intervalo [date_from, date_to],
        inclusive nos dois extremos (T-022/T-023). REFUNDED não entra
        no dashboard — reversão total (MVP v6 §11.4)."""
        stmt = (
            self._scoped()
            .where(Sale.status == SaleStatus.ACTIVE)
            .where(Sale.sold_at >= date_from)
            .where(Sale.sold_at <= date_to)
        )
        return list(self._session.scalars(stmt))

    def list_sold_on(self, day: date) -> list[Sale]:
        """Todas as vendas do dia, em qualquer status (o caixa mostra as estornadas à parte)."""
        return list(self._session.scalars(self._scoped().where(Sale.sold_at == day)))

    def has_any_sale(self) -> bool:
        """T-022a, contrato C-2: existe ALGUMA venda no histórico do
        tenant, independente do período filtrado — distingue "nunca
        vendeu nada" (first-run) de "não vendeu neste mês"."""
        stmt = exists(self._scoped().where(Sale.status == SaleStatus.ACTIVE)).select()
        return bool(self._session.scalar(stmt))

    def count_for_patient(self, patient_id) -> int:
        """Retorna quantidade de vendas ativas de uma paciente."""
        stmt = (
            self._scoped()
            .where(Sale.patient_id == patient_id)
            .where(Sale.status == SaleStatus.ACTIVE)
        )
        return len(list(self._session.scalars(stmt)))

    def list_for_patient(self, patient_id: UUID, limit: int) -> list[Sale]:
        """Vendas da paciente em qualquer status (a linha do tempo mostra
        cancelada/estornada como tal), mais recentes primeiro."""
        stmt = (
            self._scoped()
            .where(Sale.patient_id == patient_id)
            .order_by(Sale.sold_at.desc(), Sale.created_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt))

    def list_all_for_patient(self, patient_id: UUID) -> list[Sale]:
        """Todas as vendas da paciente, em qualquer status, mais recentes
        primeiro (LGPD: anonimizar e exportar)."""
        stmt = (
            self._scoped()
            .where(Sale.patient_id == patient_id)
            .order_by(Sale.sold_at.desc(), Sale.created_at.desc())
        )
        return list(self._session.scalars(stmt))
