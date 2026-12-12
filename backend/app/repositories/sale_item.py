from datetime import date
from uuid import UUID

from sqlalchemy import select

from app.models.procedure import Procedure
from app.models.sale import Sale, SaleStatus
from app.models.sale_item import SaleItem
from app.repositories.base import TenantRepository


class SaleItemRepository(TenantRepository[SaleItem]):
    model = SaleItem

    def list_for_sale(self, sale_id: UUID) -> list[SaleItem]:
        stmt = self._scoped().where(SaleItem.sale_id == sale_id)
        return list(self._session.scalars(stmt))

    def list_with_sale_totals_in_period(
        self, date_from: date, date_to: date
    ) -> list[tuple[SaleItem, Sale]]:
        """Itens de vendas ACTIVE com sold_at no período — junto com a
        Sale pai, para o ranking (TASK-024) precisar de split/fee/gross
        da venda inteira para ratear entre os itens (§13, v7.1)."""
        stmt = (
            self._scoped()
            .join(Sale, Sale.id == SaleItem.sale_id)
            .where(Sale.status == SaleStatus.ACTIVE)
            .where(Sale.sold_at >= date_from)
            .where(Sale.sold_at <= date_to)
            .add_columns(Sale)
        )
        return [(item, sale) for item, sale in self._session.execute(stmt).all()]

    def procedure_names_by_sale(self, sale_ids: list[UUID]) -> dict[UUID, list[str]]:
        """Nomes dos procedimentos de cada venda (ordem estável)."""
        if not sale_ids:
            return {}
        stmt = (
            select(SaleItem.sale_id, Procedure.name)
            .select_from(SaleItem)
            .join(Procedure, Procedure.id == SaleItem.procedure_id)
            .where(SaleItem.professional_id == self._professional_id)
            .where(SaleItem.sale_id.in_(sale_ids))
            .order_by(SaleItem.created_at, SaleItem.id)
        )
        result: dict[UUID, list[str]] = {}
        for sale_id, name in self._session.execute(stmt):
            result.setdefault(sale_id, []).append(name)
        return result
