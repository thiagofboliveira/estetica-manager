"""Reescreve o resumo de alertas das fichas antigas com a resposta ("Alergia?: Sim").

Fichas preenchidas antes de 2026-12-10 guardaram só o TÍTULO da pergunta no resumo, e a ficha
da paciente mostrava "Possui alergia...?" sem dizer o que ela respondeu (RB-04 da revisão de UX).
O código novo já grava "Título: resposta"; esta migration corrige as que já existem.

Idempotente: recalcula a partir das respostas e do gatilho de hoje. Se a pergunta já não existe
ou não dispara mais, mantém o texto antigo (não apaga alerta clínico).

Revision ID: 0053
Revises: 0052
Create Date: 2026-12-11
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.domain.anamnesis.risk import risk_alert_text

revision: str = "0053"
down_revision: str | None = "0052"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    conn = op.get_bind()
    # As tabelas têm RLS FORÇADO: o próprio dono precisa do bypass de plataforma (só nesta transação).
    conn.execute(sa.text("SELECT set_config('app.bypass_tenant', 'true', true)"))

    submissions = conn.execute(
        sa.text(
            "SELECT id, template_id, answers, risk_alerts_summary "
            "FROM anamnesis_submissions WHERE has_risk_alerts IS TRUE"
        )
    ).fetchall()

    questions_by_template: dict[object, list[tuple[str, str, str | None]]] = {}
    for sub in submissions:
        if sub.template_id not in questions_by_template:
            rows = conn.execute(
                sa.text(
                    "SELECT id::text, title, risk_trigger_value FROM anamnesis_questions "
                    "WHERE template_id = :t AND is_risk_alert IS TRUE ORDER BY order_index"
                ),
                {"t": sub.template_id},
            ).fetchall()
            questions_by_template[sub.template_id] = [(r[0], r[1], r[2]) for r in rows]

        answers = sub.answers or {}
        recomputed = [
            text
            for qid, title, trigger in questions_by_template[sub.template_id]
            if (text := risk_alert_text(title, trigger, answers.get(qid))) is not None
        ]
        if recomputed and recomputed != list(sub.risk_alerts_summary or []):
            conn.execute(
                sa.text("UPDATE anamnesis_submissions SET risk_alerts_summary = CAST(:s AS jsonb) WHERE id = :id"),
                {"s": json.dumps(recomputed, ensure_ascii=False), "id": sub.id},
            )


def downgrade() -> None:
    # Dado corrigido não volta ao formato antigo: o texto novo contém o antigo e não perde informação.
    pass
