from app.models.push_subscription import PushSubscription
from app.repositories.base import TenantRepository


class PushSubscriptionRepository(TenantRepository[PushSubscription]):
    model = PushSubscription

    def get_by_endpoint(self, endpoint: str) -> PushSubscription | None:
        return self._session.scalar(
            self._scoped().where(PushSubscription.endpoint == endpoint)
        )

    def list_all(self) -> list[PushSubscription]:
        return list(self._session.scalars(self._scoped()))
