from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import aliased

from app.domain.retention.enums import ReturnOpportunityStatus
from app.models.return_opportunity import ReturnOpportunity
from app.models.sale import Sale, SaleStatus
from app.repositories.base import TenantRepository


class ReturnOpportunityRepository(TenantRepository[ReturnOpportunity]):
    model = ReturnOpportunity

    def get_by_id(self, opp_id: UUID) -> ReturnOpportunity | None:
        stmt = self._scoped().where(ReturnOpportunity.id == opp_id)
        return self._session.scalar(stmt)

    def list_active(
        self, statuses: list[ReturnOpportunityStatus] | None = None
    ) -> list[ReturnOpportunity]:
        stmt = self._scoped()
        if statuses:
            stmt = stmt.where(ReturnOpportunity.status.in_(statuses))
        else:
            # Por padrao lista nao-fechadas e nao-descartadas
            stmt = stmt.where(
                ReturnOpportunity.status.not_in(
                    [
                        ReturnOpportunityStatus.CLOSED,
                        ReturnOpportunityStatus.DISMISSED,
                    ]
                )
            )
        stmt = stmt.order_by(ReturnOpportunity.due_date.asc())
        return list(self._session.scalars(stmt))

    def find_open_for_patient_and_procedure(
        self, patient_id: UUID, procedure_id: UUID
    ) -> list[ReturnOpportunity]:
        stmt = self._scoped().where(
            ReturnOpportunity.patient_id == patient_id,
            ReturnOpportunity.procedure_id == procedure_id,
            ReturnOpportunity.status.in_(
                [
                    ReturnOpportunityStatus.OPEN,
                    ReturnOpportunityStatus.CONTACTED,
                    ReturnOpportunityStatus.NO_RESPONSE,
                ]
            ),
        )
        return list(self._session.scalars(stmt))

    def close_for_patient_and_procedures(
        self,
        patient_id: UUID,
        procedure_ids: list[UUID],
        resolved_by_sale_id: UUID,
    ) -> int:
        """Fecha oportunidades abertas/contatadas do mesmo procedimento na nova venda (TASK-028)."""
        stmt = self._scoped().where(
            ReturnOpportunity.patient_id == patient_id,
            ReturnOpportunity.procedure_id.in_(procedure_ids),
            ReturnOpportunity.status.in_(
                [
                    ReturnOpportunityStatus.OPEN,
                    ReturnOpportunityStatus.CONTACTED,
                    ReturnOpportunityStatus.BOOKED,
                    ReturnOpportunityStatus.NO_RESPONSE,
                ]
            ),
        )
        opps = list(self._session.scalars(stmt))
        for opp in opps:
            opp.status = ReturnOpportunityStatus.CLOSED
            opp.resolved_by_sale_id = resolved_by_sale_id
        return len(opps)

    def reopen_resolved_by_sale(self, sale_id: UUID) -> int:
        """Reabre oportunidades que a venda fechou — usado no cancelamento/estorno,
        para a paciente voltar a aparecer em "Quem chamar hoje"."""
        stmt = self._scoped().where(
            ReturnOpportunity.resolved_by_sale_id == sale_id,
            ReturnOpportunity.status == ReturnOpportunityStatus.CLOSED,
        )
        opps = list(self._session.scalars(stmt))
        for opp in opps:
            opp.status = ReturnOpportunityStatus.OPEN
            opp.resolved_by_sale_id = None
        return len(opps)

    def list_attributed(
        self, date_from: date | None = None, date_to: date | None = None
    ) -> list[tuple[ReturnOpportunity, Sale]]:
        """Busca oportunidades resolvidas por vendas no período com join na Sale (EPIC-S2-01, TASK-BACK-S2-02)."""
        opp = aliased(ReturnOpportunity, self._scoped().subquery())
        stmt = (
            select(opp, Sale)
            .join(Sale, opp.resolved_by_sale_id == Sale.id)
            .where(
                # Defesa em profundidade no join: _scoped() já filtra
                # a oportunidade pelo tenant via subquery.
                Sale.professional_id == self._professional_id,
                opp.contacted_at.is_not(None),
                opp.resolved_by_sale_id.is_not(None),
                Sale.status == SaleStatus.ACTIVE,
                # G-12: Oportunidades de importação não contam como receita atribuível (§18.1)
                opp.source != "IMPORT",
            )
        )
        if date_from:
            stmt = stmt.where(Sale.sold_at >= date_from)
        if date_to:
            stmt = stmt.where(Sale.sold_at <= date_to)
        return list(self._session.execute(stmt).all())
