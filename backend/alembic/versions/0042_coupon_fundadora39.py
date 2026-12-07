"""Cupom FUNDADORA39: mensal de R$ 80 por R$ 39 para as primeiras clientes — PV-06

Decisão do fundador em 06/12/2026: a página de planos continua em R$ 80; o
R$ 39 é desconto entregue a quem recebe o cupom. FIXED de R$ 41,00 restrito ao
ciclo MONTHLY. O valor com desconto vira o `value` da assinatura no Asaas, então
vale em toda cobrança, não só na primeira. Limitado a 20 usos.

Revision ID: 0042
Revises: 0041
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0042"
down_revision: str | None = "0041"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO coupons (id, code, discount_type, discount_value, is_active, max_redemptions, allowed_cycles)
        VALUES (gen_random_uuid(), 'FUNDADORA39', 'FIXED', 41.00, true, 20, 'MONTHLY')
        ON CONFLICT (code) DO NOTHING;
        """
    )


def downgrade() -> None:
    # Só remove se ninguém usou: apagar um cupom resgatado deixaria
    # subscriptions.coupon_id apontando para o nada.
    op.execute("DELETE FROM coupons WHERE code = 'FUNDADORA39' AND times_redeemed = 0")
