from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.plan import Plan, PlanFeature
from app.models.subscription import Subscription


class PlanRepository:
    """Planos e as funcionalidades ligadas em cada um.

    Configuração da plataforma, sem tenant: qualquer sessão lê (RLS de leitura
    aberta); só a sessão do Super Admin (`app.bypass_tenant`) consegue escrever.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_plans(self) -> list[Plan]:
        stmt = select(Plan).order_by(Plan.sort_order.asc(), Plan.name.asc())
        return list(self._session.scalars(stmt).all())

    def get(self, plan_id: str) -> Plan | None:
        return self._session.get(Plan, plan_id)

    def get_default(self) -> Plan | None:
        return self._session.scalars(
            select(Plan).where(Plan.is_default.is_(True))
        ).first()

    def features_of(self, plan_id: str) -> dict[str, bool]:
        rows = self._session.scalars(
            select(PlanFeature).where(PlanFeature.plan_id == plan_id)
        ).all()
        return {r.feature_key: r.enabled for r in rows}

    def features_by_plan(self) -> dict[str, dict[str, bool]]:
        out: dict[str, dict[str, bool]] = {}
        for r in self._session.scalars(select(PlanFeature)).all():
            out.setdefault(r.plan_id, {})[r.feature_key] = r.enabled
        return out

    def set_feature(self, plan_id: str, feature_key: str, enabled: bool) -> None:
        row = self._session.get(PlanFeature, (plan_id, feature_key))
        if row is None:
            self._session.add(
                PlanFeature(plan_id=plan_id, feature_key=feature_key, enabled=enabled)
            )
        else:
            row.enabled = enabled
        self._session.flush()

    def set_default(self, plan_id: str) -> None:
        # Desmarca antes de marcar: o índice único parcial aceita só um padrão.
        self._session.execute(
            update(Plan).where(Plan.is_default.is_(True)).values(is_default=False)
        )
        self._session.flush()
        self._session.execute(
            update(Plan).where(Plan.id == plan_id).values(is_default=True)
        )
        self._session.flush()

    def clinic_counts(self) -> dict[str, int]:
        stmt = select(Subscription.plan_id, func.count(Subscription.id)).group_by(
            Subscription.plan_id
        )
        return {plan_id: count for plan_id, count in self._session.execute(stmt).all()}

    def subscription_plan_by_clinic(self) -> dict[UUID, str]:
        stmt = select(Subscription.clinic_id, Subscription.plan_id)
        return dict(self._session.execute(stmt).all())
