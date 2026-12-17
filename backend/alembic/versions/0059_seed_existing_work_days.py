"""work_days: salva o horário que já vale hoje para as contas existentes

Com esta PR, o link público só abre depois que a profissional salva o horário.
Sem isto, o deploy fecharia o link de quem já recebe agendamentos e nunca salvou
o horário (em produção, todas as contas: a dr-fabiana tinha 16 agendamentos nos
últimos 30 dias).

Para cada profissional sem nenhuma linha em `work_days`, grava os 7 dias abertos
na janela que a agenda já usava como padrão (`financial_settings.work_start_time`
e `work_end_time`; sem configuração, 08:00 às 18:00, o padrão da 0010). A grade
oferecida continua exatamente a mesma, domingo incluído; só passa a estar salva.
Contas criadas depois deste deploy seguem a regra nova (link fechado até salvar).

Quem já salvou o horário não é tocado. A profissional muda tudo depois em
Agenda → Horários e folgas.

Revision ID: 0059
Revises: 0058
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0059"
down_revision: str | None = "0058"
branch_labels: Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Mesma janela que AgendaService.get_free_slots usa quando não há work_days.
# A trava de `ck_work_days_hours` (fim > início) é respeitada: uma janela inválida
# não seria oferecida de qualquer forma, então a conta fica sem linha.
SEED_SQL = """
INSERT INTO work_days (id, professional_id, weekday, is_open, start_time, end_time,
                       created_at, updated_at)
SELECT gen_random_uuid(), p.id, d.weekday, true, w.start_time, w.end_time, now(), now()
FROM professionals p
CROSS JOIN LATERAL (
    SELECT COALESCE(fs.work_start_time, TIME '08:00') AS start_time,
           COALESCE(fs.work_end_time, TIME '18:00') AS end_time
    FROM (SELECT 1) AS one
    LEFT JOIN LATERAL (
        SELECT f.work_start_time, f.work_end_time
        FROM financial_settings f
        WHERE f.professional_id = p.id
        ORDER BY f.created_at ASC
        LIMIT 1
    ) fs ON true
) w
CROSS JOIN generate_series(0, 6) AS d(weekday)
WHERE NOT EXISTS (SELECT 1 FROM work_days x WHERE x.professional_id = p.id)
  AND w.end_time > w.start_time
"""


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        # work_days tem FORCE ROW LEVEL SECURITY: sem o bypass, um usuário de
        # migração sem BYPASSRLS não enxergaria nem gravaria linha nenhuma.
        op.execute("SELECT set_config('app.bypass_tenant', 'true', true)")
    op.execute(SEED_SQL)


def downgrade() -> None:
    # Sem volta automática: depois do deploy a profissional pode ter editado estas
    # linhas, e não há como separar o que foi semeado do que ela salvou. Mantê-las
    # não muda nada no código anterior, que usava a mesma janela sem as linhas.
    pass
