from uuid import UUID

from app.models.sale_payment import SalePayment
from app.repositories.base import TenantRepository


class SalePaymentRepository(TenantRepository[SalePayment]):
    model = SalePayment

    def list_for_sale(self, sale_id: UUID) -> list[SalePayment]:
        stmt = self._scoped().where(SalePayment.sale_id == sale_id).order_by(SalePayment.position)
        return list(self._session.scalars(stmt))
