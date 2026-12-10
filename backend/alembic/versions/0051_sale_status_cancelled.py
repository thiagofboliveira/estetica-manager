"""sale_status: adiciona CANCELLED

O modelo e o serviço cancelam venda com SaleStatus.CANCELLED, mas o tipo nativo
criado na 0002 só tinha ACTIVE e REFUNDED: cancelar uma venda de verdade falhava no
banco com "invalid input value for enum sale_status". Os testes usavam mocks e não viam.

Revision ID: 0051
Revises: 0050
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0051"
down_revision: str | None = "0050"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ALTER TYPE ... ADD VALUE não roda dentro de transação com uso do valor novo.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE sale_status ADD VALUE IF NOT EXISTS 'CANCELLED'")


def downgrade() -> None:
    # Postgres não remove valor de enum. Manter o valor é inofensivo; o downgrade é no-op.
    pass
