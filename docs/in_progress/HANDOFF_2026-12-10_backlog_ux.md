# Handoff — backlog da análise de UX (2026-12-10)

Estado ao fim da sessão que implementou a base do backlog [BACKLOG_ANALISE_UX_2026-12-10.md](../pending/BACKLOG_ANALISE_UX_2026-12-10.md) (IDs `RB`, `RA`, `RV`, `RC`, `RR`, `RN`, `RP`, `RD`, `RW`, `RS`) a partir do relatório de UX do mesmo dia. Este documento diz **onde estamos, o que ninguém clicou ainda e o que fazer a seguir**. O tracker item a item, com a evidência de cada status, está no backlog.

## Estado verificado (HEAD `ff29cfe`, `main`, já no GitHub)

| Verificação | Resultado |
|---|---|
| `cd backend && ASAAS_API_KEY= .venv/bin/pytest -q` | 633 passed, 2 errors (`test_supabase_auth_integration`: login real no Supabase, falta credencial de teste) |
| `.venv/bin/ruff check .` | limpo |
| `cd frontend && npx tsc -b` | ok |
| `npx vitest run` | 88 passed |
| Backlog | 13 `[x]` · 19 `[~]` · 1 `[!]` · 6 `[-]` · 44 `[ ]` |

**A branch foi mergeada na `main` por fast-forward (12 commits) e o deploy pode ter rodado `alembic upgrade head` com 6 migrations de uma vez.** Nada disso foi clicado em navegador contra a API real. `[x]` no backlog significa "teste contra o Postgres"; `[~]` significa "código pronto, falta clicar".

## O que ainda NÃO está provado (faça antes de confiar)

| ID | Task | Status | Nota |
|---|---|:--:|---|
| `V-01` | Confirmar que as migrations `0047`..`0052` aplicaram em produção | `[ ]` | São 6 de uma vez. A `0051` corrige o cancelamento de venda |
| `V-02` | Cancelar uma venda de verdade | `[ ]` | Antes dava erro 500 (`sale_status` sem `CANCELLED`). Vale olhar os logs por tentativas antigas com erro |
| `V-03` | **Pix de R$ 1,00 num banco real** | `[ ]` | O copia e cola (`domain/payments/pix.py`) só foi validado contra o vetor padrão do CRC. **Não ofereça cobrança Pix a clientes antes disto** |
| `V-04` | Clicar as telas novas contra a API real | `[ ]` | `/caixa`, `/agenda/horarios`, aba "Do dia a dia" em Despesas, "Concluir e cobrar" e "Remarcar" nos cards, aviso "sem desfecho", passe livre no painel Super Admin |
| `V-05` | Push de agendamento com o app fechado | `[ ]` | Implementado antes (Web Push, VAPID), nunca testado em aparelho real |

## O que mudou de estrutural (leia antes de mexer)

- **Seis migrations novas**, todas depois da `0046`: `0047` passe livre · `0048` duração do procedimento · `0049` horário e bloqueios (RLS) · `0050` chave Pix · `0051` `sale_status` + `CANCELLED` · `0052` despesas avulsas (RLS) e vencimento. **Não inspecionei a migrations da branch `fix/billing-sandbox-asaas`:** se ela tiver migration própria, a numeração conflita ao juntar.
- **Tabelas novas com RLS** (`FORCE`, `USING` e `WITH CHECK`): `work_days`, `schedule_blocks`, `variable_expenses`, `push_subscriptions`. O teste de arquitetura pega policy faltando.
- **Armadilha de enum nativo (RB-20):** o modelo usa `Enum(..., native_enum=False)`, mas o tipo no Postgres foi criado nativo. Valor novo no código sem `ALTER TYPE ... ADD VALUE` em migration quebra **só no banco real**, e os testes com mock não veem. `tests/test_enums_banco.py` compara cada `Enum` com o banco e falha se divergir. Ao criar status novo, rode ele.
- **Horário livre é domínio puro** (`app/domain/agenda/free_slots.py`): cada compromisso ocupa a duração do seu procedimento (`procedures.duration_minutes`, `NULL` = horário padrão da agenda), almoço e bloqueios entram como intervalos exatos, e horário passado é descartado no fuso da profissional (I4). Vale para o link público e o Modo Ocupado.
- **Sem configuração, nada muda:** sem linhas em `work_days`, vale a janela global de `financial_settings` em todos os 7 dias (domingo incluso). A tela avisa isso.
- **Reserva vira venda herda o horário** (`SaleService.create`): antes a sessão nascia sem data e o atendimento sumia da agenda. Só reserva `SCHEDULED` converte; senão 409.
- **Remarcar zera a confirmação** (profissional e link da paciente), porque ela valia para o horário antigo.
- **Passe livre** (`clinics.free_pass`, painel Super Admin): `BillingService.get_status` devolve assinatura ativa e `is_free_pass`; o banner de teste some. O plano `enterprise` é só rótulo e **não** dá acesso.
- **Pix é estático:** o banco recebe, mas o sistema **não é avisado**; a conferência é manual (dito na tela, I7). Confirmação automática exigiria Pix dinâmico de um PSP (o Asaas já integrado, por exemplo).
- **Caixa do dia é previsão, não extrato:** "entra no dia" segue a forma de pagamento (Pix, débito, dinheiro, transferência); crédito fica "a receber". Saídas são só as despesas avulsas (`variable_expenses`).
- **Dinheiro:** `format_brl` e o Pix usam `Decimal`, nunca float. `ReceiptOut`, `CashDayOut` e as despesas devolvem string (I1). Percentual da API em pontos (`"3.2000"`) usa `formatPercentPoints`, não `formatRate` (que espera fração).

## Decisões pendentes do dono do projeto

| ID | Task | Status | Nota |
|---|---|:--:|---|
| `RW-00` | API oficial do WhatsApp (paga por mensagem) ou integração não oficial (gratuita, pode bloquear o número da cliente) | `[ ]` | Bloqueia o lembrete automático (`RW-01`), o item de maior retorno contra o no-show de ~20% da entrevista |
| `RV-06b` | A despesa avulsa deve entrar no "Lucro real do mês" e no ponto de equilíbrio? | `[ ]` | Hoje **não entra**: mexer no número principal do produto é decisão de produto |
| `RR-08` | Falta em **reserva sem venda** não gera retorno (I6) | `[ ]` | A oportunidade nasce de `sale_item`; uma reserva não tem. Exige oportunidade sem origem em venda: capacidade, decidir antes de codar |
| `RB-21` | Despesa fixa com `active_from` futuro é contada hoje (dashboard e total) | `[ ]` | Comportamento antigo do dashboard (`list_active()` ignora `active_from`). Corrigir o dashboard e o total juntos, senão divergem |
| `RA-04b` | Bloqueio de dia inteiro usa o fuso do **aparelho**, não o da profissional | `[ ]` | Só importa se os fusos diferirem. Correção: o backend montar o intervalo a partir de datas |
| `RB-11` | `AI_PROVIDER` e a chave em produção | `[!]` | Só configuração; a tela já diz "sugestão automática não está disponível" |

## Próximos passos sugeridos (nesta ordem)

1. **Fechar `V-01`..`V-05`** antes de empilhar código: quase tudo está sem clique.
2. **`RV-02` e `RV-03`** (pagamento dividido, venda retroativa): mexem no cálculo da venda; rode a matriz de 5 configurações e respeite I3 (snapshot).
3. **`RV-07` e `RV-08`** (simulador com imposto, relatórios).
4. **`RA-03`** (painel de detalhes do atendimento) e o restante de `RA-09`/`RA-10`.
5. **`RR` e `RN`** (unificar as filas de relacionamento, menu em 5 itens, Início enxuto): é reorganização de telas, **faça olhando o resultado**.
6. **`RW` e `RD`** só depois de `RW-00`.

## Cuidados para quem continuar

- **Rode os testes com `ASAAS_API_KEY=` vazia.** O `backend/.env` local tem a chave preenchida e 2 testes de billing assumem que ela não existe. Quem tem o sandbox do Asaas deve isolar isso.
- **O tenant de teste é compartilhado.** Teste que altera horário, chave Pix, bloqueios ou vendas no crédito **precisa restaurar no fim** (ver `test_work_schedule.py` e `test_cash_day.py`): outros testes sorteiam dias futuros e quebram de forma intermitente. Os limitadores da agenda pública agora são limpos antes de cada teste (`conftest.py`).
- **A branch `fix/billing-sandbox-asaas` tem 2 commits meus por engano** (backlog em `docs/` e os 4 bugs RB-02/04/05/15). Ao mergeá-la, haverá duplicata de conteúdo.
- **A branch `feat/backlog-analise-ux` está inteira na `main`** e pode ser apagada.
- **Dois bugs achados no caminho**, não estavam no relatório: a conversão de reserva em venda apagava o atendimento da agenda, e cancelar venda dava 500 (ver `RB-20`). Ambos corrigidos e com teste.
- **Princípio do projeto:** um número errado é pior que nenhum. Todo valor estimado leva rótulo (I7); o que o sistema não sabe (conciliação bancária, despesa do dia) fica explícito, não inventado.
- **A documentação já divergiu do código antes.** Audite no código antes de confiar em qualquer status, inclusive neste.
