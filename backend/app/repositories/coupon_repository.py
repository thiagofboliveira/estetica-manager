from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.coupon import Coupon


class CouponRepository:
    """Repositório de cupons promocionais da plataforma."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_code(self, code: str) -> Coupon | None:
        clean = code.strip().lower()
        stmt = select(Coupon).where(func.lower(Coupon.code) == clean)
        return self._session.scalars(stmt).one_or_none()

    def get_by_id(self, coupon_id: UUID) -> Coupon | None:
        return self._session.scalars(
            select(Coupon).where(Coupon.id == coupon_id)
        ).one_or_none()

    def increment_redemption(self, coupon_id: UUID) -> bool:
        """Reserva 1 resgate de forma atômica e condicional.

        O UPDATE só acontece se ainda houver vaga (`max_redemptions`), então
        dois checkouts concorrentes nunca ultrapassam o limite. Retorna False
        se o cupom esgotou. Roda em transação própria (cupons são globais,
        com RLS estrito)."""
        from sqlalchemy import or_

        from app.db.session import unsafe_session_without_tenant

        with unsafe_session_without_tenant("increment coupon redemption") as sys_sess:
            stmt = (
                update(Coupon)
                .where(
                    Coupon.id == coupon_id,
                    or_(
                        Coupon.max_redemptions.is_(None),
                        Coupon.times_redeemed < Coupon.max_redemptions,
                    ),
                )
                .values(times_redeemed=Coupon.times_redeemed + 1)
            )
            return sys_sess.execute(stmt).rowcount == 1

    def release_redemption(self, coupon_id: UUID) -> None:
        """Devolve a reserva quando o checkout falha depois dela."""
        from app.db.session import unsafe_session_without_tenant

        with unsafe_session_without_tenant("release coupon redemption") as sys_sess:
            sys_sess.execute(
                update(Coupon)
                .where(Coupon.id == coupon_id, Coupon.times_redeemed > 0)
                .values(times_redeemed=Coupon.times_redeemed - 1)
            )

    def add(self, coupon: Coupon) -> Coupon:
        self._session.add(coupon)
        self._session.flush()
        return coupon

    def flush(self) -> None:
        self._session.flush()
