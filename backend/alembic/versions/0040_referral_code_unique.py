"""referral_code_unique: regenera códigos VIP fracos/duplicados e cria índice único

O código de indicação é a única credencial do Cartão VIP público. Códigos do
formato antigo (``ANA-1234``, 10 mil combinações) são enumeráveis e eram
possivelmente duplicados; o novo gerador produz ``ANA-K7M2Q9``.

A migration roda como owner (DATABASE_URL_MIGRATIONS), que ignora RLS, então
enxerga todos os tenants. Pacientes que já receberam um código do formato
antigo passam a ter um novo.

Revision ID: 0040
Revises: 0039
Create Date: 2026-12-06
"""

import re
import secrets
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0040"
down_revision: str | None = "0039"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

# Mesmo alfabeto de app/domain/loyalty/rules.py (sem 0/O, 1/I/L).
_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
_STRONG = re.compile(rf"^[A-Z]{{3}}-[{_ALPHABET}]{{6}}$")


def _new_code(name: str | None) -> str:
    letters = "".join(c for c in (name or "").upper() if "A" <= c <= "Z")
    prefix = letters[:3] if len(letters) >= 3 else "VIP"
    return f"{prefix}-" + "".join(secrets.choice(_ALPHABET) for _ in range(6))


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT id, name, referral_code FROM patients "
            "WHERE referral_code IS NOT NULL ORDER BY created_at, id"
        )
    ).fetchall()

    taken: set[str] = set()
    for pid, name, code in rows:
        norm = code.strip().upper()
        if _STRONG.match(norm) and norm not in taken:
            taken.add(norm)
            if norm != code:
                bind.execute(
                    sa.text("UPDATE patients SET referral_code = :c WHERE id = :id"),
                    {"c": norm, "id": pid},
                )
            continue
        new = _new_code(name)
        while new in taken:
            new = _new_code(name)
        taken.add(new)
        bind.execute(
            sa.text("UPDATE patients SET referral_code = :c WHERE id = :id"),
            {"c": new, "id": pid},
        )

    # As consultas comparam upper(referral_code); o índice precisa casar.
    # IF [NOT] EXISTS: bancos de dev que rodaram esta migration quando ela
    # ainda era a 0037 (antes da junção com a 0037 de assinatura) já têm o índice.
    op.execute("DROP INDEX IF EXISTS ix_patients_referral_code")
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_patients_referral_code "
        "ON patients (upper(referral_code)) WHERE referral_code IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_patients_referral_code")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_patients_referral_code ON patients (referral_code)"
    )
