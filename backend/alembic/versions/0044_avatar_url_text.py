"""avatar_url vira Text: a profissional envia a foto em vez de colar um link

Quase ninguém tem um link público da própria foto. O navegador reduz a imagem
(~256px) e envia como data URL, o mesmo modelo de `patient_photos.image_url`
(Text). String(500) não comporta; só o tipo muda, sem mexer em RLS.

Revision ID: 0044
Revises: 0043
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0044"
down_revision: str | None = "0043"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("professionals", "avatar_url", type_=sa.Text(), existing_nullable=True)


def downgrade() -> None:
    # Data URLs não cabem em 500 caracteres: apaga só essas antes de estreitar.
    op.execute("UPDATE professionals SET avatar_url = NULL WHERE length(avatar_url) > 500")
    op.alter_column("professionals", "avatar_url", type_=sa.String(500), existing_nullable=True)
