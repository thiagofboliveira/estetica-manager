# Handoff — fase 2 do backlog de UX, com 4 agentes em paralelo (2026-12-11)

A janela de contexto da sessão anterior estourou no meio de um trabalho em paralelo. Este documento diz **exatamente onde cada coisa está** e o que conferir antes de confiar. Os anteriores seguem válidos para o histórico: [HANDOFF_2026-12-10_backlog_ux.md](HANDOFF_2026-12-10_backlog_ux.md) (estado até o merge na `main`) e o tracker item a item em [BACKLOG_ANALISE_UX_2026-12-10.md](../pending/BACKLOG_ANALISE_UX_2026-12-10.md).

## 1. Estado do git (verificado ao parar)

| O quê | Valor |
|---|---|
| `main` local = `origin/main` | `ff29cfe` (já contém a fase 1: 12 commits mergeados por fast-forward) |
| Branch de trabalho | `feat/backlog-fase2`, **3 commits à frente da `main`, sem push** |
| Commits | `b213494` correções da revisão com uso real (N1-N7) · `8b9a159` RC-03 duplicadas + RV-07 simulador · `9b03b6e` RV-03 venda retroativa (**só backend**) + `TEST_DB_NAME` no conftest |
| Não commitado | `docs/README.md` (linha do handoff anterior) e os arquivos de handoff. **O dono pediu para não commitar handoff.** |
| Última suíte completa | `pytest` 668 passam + 2 erros esperados (login real no Supabase) · `vitest` 107 — **antes** do RV-03. Depois dele só rodei os testes focados (15 passam) |
| Última migration na minha branch | `0053_backfill_risk_alert_answers` |

## 2. O que falta fechar no RV-03 (venda retroativa)

Backend pronto e testado (`SaleCreate.sold_on`, recusa data futura e acima de 366 dias, grava `retroactive`/`recorded_on` no snapshot, 5 testes). **Falta o front:** `sold_on?: string` em `SaleCreateInput` (`frontend/src/features/sales/api.ts`) e um campo "A venda foi em outro dia?" em `SaleForm.tsx` e `PackageSaleForm.tsx` (checkbox que revela `<input type="date" max=hoje min=hoje-366>`, enviando `sold_on` só quando for diferente de hoje; usar `formatLocalDate`, **nunca** `toISOString().split("T")`). Avisar na tela que a venda retroativa usa as taxas de hoje. Depois marcar `RV-03` como `[~]` no backlog.

## 3. Os 4 agentes em paralelo (cada um numa cópia isolada)

Disparados com `isolation: worktree`. Eles **não** estão mergeados e **não** editaram o backlog. Para listar o que cada um produziu: `git worktree list` e `git -C <caminho> log --oneline ff29cfe..HEAD`.

| Tarefa | Cópia (`.claude/worktrees/…`) | Escopo | Migration reservada |
|---|---|---|---|
| RS-01 + RS-02 painel SaaS | `agent-a7b56ae0acea4f429` | métricas por clínica (MRR, teste, risco, última atividade) e auditoria do que o Super Admin **alterou** em "Entrar como" | `0054` |
| RP-01 + RP-02 identidade da página pública | `agent-a9a067ef91380828f` | nome e logo da clínica no lugar de "Plataforma Lumina", Instagram, endereço com mapa, avaliações | `0055` |
| RC-01 linha do tempo da ficha | `agent-aaa295f629233b96e` | `GET /patients/{id}/timeline` + aba na ficha | nenhuma |
| RV-08 relatórios mês a mês | `agent-a0d96170f6e02b57e` | gráfico mês a mês + tabela por procedimento no lugar dos cartões repetidos | nenhuma |

### Resultados já recebidos (relatórios dos agentes; o commit foi conferido no git, o resto é palavra deles)

| Tarefa | Estado | Commit | O que o agente diz | O que NÃO foi provado |
|---|---|---|---|---|
| **RV-08** relatórios | entregue, **não integrado** | `b18b899` em `worktree-agent-a0d96170f6e02b57e` (16 arquivos, sem migration) | `GET /reports/monthly` (série contínua, valores string, soma em Decimal em função pura), gráfico de barras + tabela por procedimento no lugar dos ~8 cartões; 6 testes novos de backend; `vitest` 93 e `tsc` limpos | Tela **não aberta no navegador** (360px, padrão listrado nos temas claro e escuro). A aba financeira esconde a barra de período global. "Lucro real" do gráfico é o das vendas, **antes** das despesas fixas. Tabela só mostra 100 procedimentos. Suíte dele: 1 falha que passou isolada (`test_public_booking_consent`) e o bootstrap do banco de teste falhou 2 vezes por corrida entre agentes |
| **RP-01/RP-02** identidade pública | entregue, **não integrado** | `91d400a` em `worktree-agent-a9a067ef91380828f` | O "Lumina" vinha de um selo "Agenda Verificada Lumina" (removido); título e aba com o nome da clínica; Instagram, endereço e "Ver no mapa" no perfil e na página; migration `0055` com 2 colunas; `pytest` 644 passam; `vitest` 93 | Tela **não aberta**. Ele **editou o `conftest.py`** (a mesma linha do `TEST_DB_NAME`: merge deve sair limpo). **Migration `0055` com `down_revision = "0052"`**: ao integrar, encadear depois da 0054 (ver abaixo) |

| **RC-01** linha do tempo | entregue, **não integrado** | `5ea9383` em `worktree-agent-aaa295f629233b96e` (sem migration) | `GET /patients/{id}/timeline?limit&offset` (sessões, vendas, reservas, fichas, fotos, pontos; ordem decrescente; `has_more`; outro tenant dá 404); domínio puro em `app/domain/patients/timeline.py`; aba "Linha do tempo" com "carregar mais"; 13 testes novos (9 de domínio, 4 contra o Postgres, incluindo cross-tenant); `vitest` 91 | Aba **nunca clicada**, sem teste de componente. Suíte completa dele: **3 falhas** (`test_backup_restore` e 2 de `test_slots_consistency`) que passaram isoladas; ele atribui ao Postgres compartilhado entre os agentes e **não repetiu a suíte inteira**. Uma venda retroativa aparece ao meio-dia local do dia informado (o instante real não é guardado). Ficam fora da linha do tempo reservas canceladas, faltas e convertidas, e mensagens de WhatsApp (o sistema não as guarda) |

| **RS-01/RS-02** painel SaaS | entregue, **não integrado** | `a34bf23` em `worktree-agent-a7b56ae0acea4f429` | `GET /super-admin/saas-metrics` (status, dias de teste, **MRR**, agendamentos e vendas em 30 dias, última atividade, risco) + tela `/super-admin/metricas`; migration `0054` (`impersonation_actions`, sem RLS) + middleware que grava toda escrita (POST/PUT/PATCH/DELETE) feita sob "Entrar como", sem corpo nem query string + `GET /super-admin/impersonation-actions`; 13 testes novos; `pytest` 646 passam | **A `0054` tem `down_revision = "0053"`, que não existe na cópia dele**: ele testou com um stub local apagado antes do commit. **Tela nunca aberta.** **MRR não está provado:** ele **assumiu** que `Subscription.amount` guarda o valor do ciclo inteiro (195 no trimestral, 600 no anual) e não conferiu no checkout real do Asaas; com cupom o valor gravado pode já vir com desconto. **Confira isso antes de confiar no número** (um MRR errado é pior que nenhum). O painel mostra ids truncados, não nomes. Contagens leem por sessão de tenant, O(nº de profissionais) por chamada |

**Os 4 agentes terminaram.** Falta integrar. **O RS toca em código sensível:** `app/core/security.py` (`get_current_professional_id` ganhou o parâmetro `request: Request` e marca `request.state.impersonation`) e `app/main.py` (um middleware HTTP novo). Revise esse diff com atenção antes do merge: é o caminho de autenticação, de onde sai o `professional_id` (I2).

**Ordem sugerida de integração** (uma por vez, suíte completa depois de cada uma): RV-08 → RC-01 → RP → RS. Migrations: RP vira `0055` depois da `0054` do RS; **integre o RS antes do RP** ou renumere, e confira `alembic heads` com uma cabeça só.

**Atenção ao integrar o RC-01:** ele mexeu em 6 repositórios (só métodos novos no fim) e em `deps.py`, `patients.py` e `PatientDetailPage.tsx`. A minha branch também mexeu em `patients.py`, `deps.py` (merge) e `PatientDetailPage.tsx` (RC-04/RC-03): espere conflito nesses três e resolva com cuidado, preservando as duas pontas. A rota nova `/{patient_id}/timeline` precisa continuar antes de `/{patient_id}` só se houver conflito de path; aqui não há.

Nota sobre o `.env.local`: o front de cada cópia precisa de `frontend/.env.local` (gitignored) com `VITE_API_URL`, senão `usePatient.test.tsx` falha. Copie o da cópia principal.

### ⚠️ Problema conhecido: elas partiram da `main` (`ff29cfe`), não da minha branch

Foi o que `git worktree list` mostrou. Consequências, todas a conferir:

1. **Não têm a migration `0053`**, a retroatividade nem o `TEST_DB_NAME`. Os agentes foram instruídos a encadear a migration em `down_revision = "0053"`, que **não existe** na cópia deles; podem ter encadeado em `0052`, ou parado. Ao integrar: `RS` fica `0054` (down `0053`), `RP` fica `0055` (down `0054`), e **só pode haver uma cabeça** (`alembic heads` deve listar uma).
2. **Podem ter usado o mesmo banco de teste (`estetica_test`)**: sem o `TEST_DB_NAME` no conftest delas, suítes simultâneas recriam o mesmo banco umas das outras. **Não confie nas contagens de testes que eles reportarem**; reexecute tudo depois de integrar.
3. Como integrar cada uma (a ordem não importa, mas faça uma por vez): na cópia do agente, `git rebase feat/backlog-fase2` (ou `git cherry-pick` dos commits dele na minha branch), resolva conflitos em `app/main.py`, `app/models/__init__.py` e `frontend/src/app/router.tsx` (edições aditivas, conflito esperado e trivial), renumere a migration se preciso, e **rode a suíte completa** depois de cada uma.
4. As notificações de término chegavam à sessão anterior, que morreu. A nova sessão **não** as recebe: inspecione as cópias direto. Os `.output` dos agentes em `/tmp/claude-1000/…/tasks/` são JSONL enorme: **não leia inteiros**.
5. Se uma cópia estiver vazia ou quebrada, descarte: `git worktree remove --force <caminho>` e refaça a tarefa na minha branch (os briefs estão resumidos na tabela acima).

## 4. Backlog: o que está feito, o que falta

Contagem por status em `BACKLOG_ANALISE_UX_2026-12-10.md` (grep `` `[x]` ``, `` `[~]` ``…). Feito nesta sessão além da fase 1: **N1-N7** da revisão com uso real (N1: data em UTC na página pública, P0; N2: "Entrar como clínica" escolhia a conta errada; N3/N4 agenda e horário; N5-N7), alerta da ficha com a resposta (migration `0053`), **RC-03** duplicadas e mesclagem, **RV-07** simulador, RC-04, RP-04, RP-05 (`.ics`), RR-04 (mensagem), RA-10 e RV-03 (backend). **As linhas do backlog de RV-03 e dos agentes ainda não foram atualizadas.**

**Dá para fazer sem decisão do dono (próximos candidatos):** `RN-04` meta sugerida pelo histórico · `RN-02` Clube VIP num lugar só · `RN-05` "pacientes/clientes" · `RN-06` botão Painel SaaS e interruptor de avisos · `RN-07` banner de teste fino · `RA-05` grade de 15/30 min · `RA-07` repetir agendamento · `RA-03` painel de detalhes · `RC-05` anamnese por procedimento · `RR-01` unificar filas · `RR-02` "enviar para a próxima" · `RR-05` link de indicação · `RV-02` pagamento dividido (mexe no cálculo: matriz de 5 configurações e I3).
**Dívidas registradas:** `RB-21` despesa fixa com início futuro · `RB-22` `FixedExpenseService.archive` e `active_from` usam a data do servidor · `RA-04b` bloqueio de dia inteiro no fuso do aparelho · `RR-08` falta em reserva sem venda não gera retorno.
**Bloqueado por decisão ou configuração:** `RW-00..05` (precisa escolher a API do WhatsApp) · `RD-01..05` (dependem de `RW`/modelo de profissão) · `RB-11`/`RS-03` (configurar `AI_PROVIDER` em produção) · `RV-06b` (despesa avulsa entra no lucro do Início?).

## 5. Ações que só o dono pode fazer

1. Decidir se sobe a `feat/backlog-fase2`. Tem o **N1 (P0)**: a clínica real pode estar marcando o dia errado depois das 21h. Uma migration nova (`0053`, só reescreve texto de alerta, idempotente).
2. Pedir à Fabiana para salvar **Agenda › Horários e folgas** (os agendamentos já feitos, domingo incluído, **não** são afetados).
3. Marcar a clínica com **passe livre** no painel Super Admin (some o aviso de teste vencido).
4. **Pix de R$ 1,00** num banco real antes de oferecer cobrança Pix a clientes.
5. Decisões: `RW-00` (API do WhatsApp), `RV-06b`, `RR-08`.

## 6. Cuidados (todos já mordemos)

- Rode os testes com **`ASAAS_API_KEY=`** vazia (o `backend/.env` local tem a chave e 2 testes de billing assumem que não).
- O **tenant de teste é compartilhado**: teste que altera horário, chave Pix, bloqueios ou vende no crédito precisa **restaurar/cancelar no fim**, e use **diferença antes/depois** em vez de total absoluto. Banco efêmero com 1 paciente dá falso positivo (foi o caso do `q` vs `search`).
- Parâmetro de busca de pacientes é **`search`**, não `q`.
- **Nunca** `new Date().toISOString().split("T")[0]` para "hoje": é UTC (I4). Use `formatLocalDate`/`localDateAfter`.
- Valor novo em enum do código **exige** migration `ALTER TYPE … ADD VALUE`; `tests/test_enums_banco.py` pega.
- Depois de `git add`, **não** use `git add -A docs`: arrastaria este handoff e o índice, que o dono pediu para não commitar. Adicione caminhos explícitos.
- Ao testar contra o banco de dev, `alembic upgrade head` roda no `estetica` (porta 5434). Os agentes foram proibidos de fazer isso.
- A documentação já divergiu do código antes: audite no código antes de confiar em qualquer status, inclusive neste.
