"""Duração do desconto do cupom

- coupons.duration_charges: por quantas cobranças o desconto vale. NULL = para
  sempre (comportamento de todos os cupons que já existem); 1 = só na primeira
  cobrança; N = nas N primeiras.
- subscriptions.discounted_charges_left: quantas cobranças com desconto ainda
  restam à assinatura. NULL = sem prazo (sem cupom, ou cupom permanente). É
  gravado no checkout e baixa a cada pagamento confirmado; ao chegar a 0 o
  valor da recorrência volta ao preço cheio.

Só colunas novas e anuláveis: nada muda para quem já assina.

Revision ID: 0067
Revises: 0066
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0067"
down_revision: str | None = "0066"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("coupons", sa.Column("duration_charges", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_coupons_duration_charges_positive",
        "coupons",
        "duration_charges IS NULL OR duration_charges >= 1",
    )
    op.add_column(
        "subscriptions", sa.Column("discounted_charges_left", sa.Integer(), nullable=True)
    )
    op.create_check_constraint(
        "ck_subscriptions_discounted_charges_left_nonneg",
        "subscriptions",
        "discounted_charges_left IS NULL OR discounted_charges_left >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_subscriptions_discounted_charges_left_nonneg", "subscriptions", type_="check"
    )
    op.drop_column("subscriptions", "discounted_charges_left")
    op.drop_constraint("ck_coupons_duration_charges_positive", "coupons", type_="check")
    op.drop_column("coupons", "duration_charges")
