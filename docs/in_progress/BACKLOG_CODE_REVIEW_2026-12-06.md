# Backlog — Code Review 2026-12-06

Auditoria completa do código (backend + frontend) e correções aplicadas na mesma sessão.
**Evidência no estado atual:** `pytest -q` 400 passed · `ruff check .` limpo · `npx tsc -b` ok · `vitest` 28 passed.

Legenda: `[x]` DONE com teste · `[ ]` aberto · `[-]` adiado por decisão.

## Entregue

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `CR-01` | Admin não pode se promover/promover outro a `superadmin` | `[x]` | — | Era escalada de privilégio reproduzida: admin de clínica passava a ver as clínicas de todos os clientes. `tests/test_user_role_escalation.py` |
| `CR-02` | Webhook Asaas falha fechado sem `ASAAS_WEBHOOK_SECRET` | `[x]` | — | Sem segredo qualquer um forjava `PAYMENT_CONFIRMED`. 503 fora de `ENV=development`; `hmac.compare_digest` |
| `CR-03` | `fixed_fee` entra no cálculo da venda e do simulador | `[x]` | — | Era ignorada: lucro inflado em toda venda com taxa fixa. `tests/test_sale_calculator.py` |
| `CR-04` | Custo por sessão no recálculo de `cost_realized` | `[x]` | — | Dividia o custo unitário pelo nº de sessões (pacote 4×R$50 virava R$67,50 em vez de R$180) |
| `CR-05` | Cancelar/estornar desfaz pontos, estoque e oportunidades fechadas | `[x]` | — | Permitia "farmar" pontos e bônus de indicação vendendo e cancelando. `SaleService._reverse_side_effects` |
| `CR-06` | Checkout: assinatura única, cupom atômico, erro sem vazamento | `[x]` | — | Duplo clique gerava 2 cobranças; cupom era queimado mesmo com falha no Asaas |
| `CR-07` | Paywall server-side (`require_active_subscription`) | `[x]` | — | Só existia banner no front. **Atrás de `ENFORCE_SUBSCRIPTION` (default `False`)** — ver `CR-20` |
| `CR-08` | `FORWARDED_ALLOW_IPS` no Dockerfile | `[x]` | — | Atrás do proxy, o rate limit por IP valia para a plataforma inteira (a confirmar nos logs de produção) |
| `CR-09` | Código do Cartão VIP forte + rate limit na rota pública | `[x]` | — | `ANA-1234` era enumerável e expunha nome completo + clínica (LGPD) |
| `CR-10` | Agendamento/remarcação públicos validam a grade de slots | `[x]` | — | Aceitava 03h ou 10h01 sobre uma sessão das 10h. Remarcação ignora o próprio agendamento (`exclude_item_id`) |
| `CR-11` | Anamnese enviada não pode ser sobrescrita | `[x]` | — | Registro com valor jurídico (TCLE) |
| `CR-12` | `NO_SHOW` cria oportunidade de retorno | `[x]` | — | Exigido pela I6 e não implementado |
| `CR-13` | `due_date` e "hoje" público no fuso da profissional | `[x]` | — | Violava I4 (UTC / fuso do servidor) |
| `CR-14` | Mensagem de margem negativa e pro-rata com `split_override` | `[x]` | — | `-0.3%` em vez de `-25%`; taxa pro-rata usava o split global |
| `CR-15` | Limites de tamanho nas entradas públicas e `quantity`/`installments` | `[x]` | — | `quantity=100000` criava 100 mil sessões |
| `CR-16` | CSV neutraliza injeção de fórmula | `[x]` | — | Nome vindo do link público como `=HYPERLINK(...)` executava no Excel da profissional |
| `CR-17` | Idempotência: TTL expirado, duplo clique simultâneo, 200 vs 201 | `[x]` | — | Chave expirada batia no índice único e dava 500 |
| `CR-18` | I1 no front: somas com `money`, `cost_price` como string | `[x]` | — | Somas em `Number` e dinheiro enviado como float no JSON |
| `CR-19` | Teste instável de reengajamento + 67 erros de ruff | `[x]` | — | O CI roda `ruff check .`; teste só olhava a página 1 de uma base que cresce |
| `CR-23` | Rota pública `/procedures/templates` fora do paywall | `[x]` | CR-07 | Efeito colateral do CR-07 pego pela suíte. `tests/test_paywall_routes.py` impede recorrência |
| `CR-22` | Códigos VIP regenerados + índice único em `upper(referral_code)` | `[x]` | CR-09 | Migration `0037` (sem DDL manual): regenera códigos do formato antigo/duplicados e cria `uq_patients_referral_code`. Banco de dev: 526 códigos fortes, 0 duplicados. `tests/test_referral_code_unique.py`. **Códigos antigos já compartilhados deixam de valer** (ok: não havia clientes) |
| `CR-26` | Testes do checkout (cancelamento anterior, cupom reservado/devolvido) e do TTL de idempotência | `[x]` | CR-06, CR-17 | `tests/test_billing_checkout_service.py`, `tests/test_sale_idempotency_ttl.py` (mocks de repositório; a chamada real ao Asaas não é exercitada) |
| `CR-30` | Asaas sem chave em produção falha fechado (antes devolvia assinatura "mock" com sucesso) | `[x]` | CR-06 | A cliente acharia que contratou sem ser cobrada. Mock só com `ENV=development` |
| `CR-31` | Webhook: `SUBSCRIPTION_*` lê o objeto `subscription`; evento de assinatura conhecida não cai no fallback por cliente | `[x]` | CR-02 | Cancelamento feito no painel do Asaas nunca era refletido, e o evento da assinatura antiga (que nós cancelamos na troca de ciclo) podia cancelar a nova |
| `CR-34` | Cancelamento pela própria cliente (`POST /billing/cancel` + card em `/assinatura`) | `[x]` | CR-32 | Cancela no Asaas; com assinatura ativa vira CANCELED e o acesso segue até `current_period_end`; em trial só desfaz a cobrança. Estorno encerra o acesso na hora. Testes com mocks; **falta validar o `DELETE /subscriptions` no sandbox (CR-32)** e clicar a tela |
| `CR-35` | Webhook robusto: idempotência por `paymentDate`, `PAYMENT_OVERDUE` fora de ordem ignorado, chargeback/estorno encerram o acesso e cancelam a recorrência, `PAYMENT_DELETED` sem efeito, tolerância de 2 dias no `PAST_DUE` | `[x]` | CR-32 | Antes: reenvio estendia o período, overdue velho rebaixava quem já pagou, chargeback ignorado. Testes com mocks; **os nomes e campos dos eventos (`paymentDate`, `PAYMENT_CHARGEBACK_*`) vêm da documentação do Asaas e precisam ser confirmados com um webhook real no sandbox (CR-32)** |
| `CR-25` | Banco efêmero para a suíte (`tests/conftest.py`) | `[x]` | — | Recria `estetica_test` a cada execução, roda `alembic upgrade head` e semeia clínica/usuário/profissional. 432 passed contra o banco novo; dev DB intocado (`TEST_USE_DEV_DB=1` para o modo antigo). Ajustes: backup/restore recebe URL libpq do owner; teste do dashboard cria a própria venda; teste do Supabase vincula o UID real. **CI não validado localmente**: o job usa `postgres` como owner e precisa poder criar bancos — conferir no primeiro run

## Aberto

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `CR-20` | Ligar `ENFORCE_SUBSCRIPTION=true` em produção | `[ ]` | CR-07 | Premissa antiga era falsa: **não há signup e a linha em `subscriptions` nasce sob demanda** (`get_or_create_subscription`, trial de 14 dias desde `clinic.created_at`; testado). Sem clientes, não há legado. Falta só definir a variável no deploy e, em dev, lembrar que a clínica semeada tem mais de 14 dias e receberá 402 |
| `CR-21` | "Lucro realizado" derivado (sessões expiradas e custo real dos insumos) | `[ ]` | — | `net_profit`/`margin` são congelados (I3), então esses efeitos nunca chegam ao dashboard. **Não mutar o campo**: criar valor derivado. Decisão de produto |
| `CR-24` | Rate limit em Redis | `[ ]` | — | Hoje em memória por processo; com >1 worker o limite se multiplica |
| `CR-32` | Go-live de pagamentos: smoke test no sandbox do Asaas (checkout PIX/cartão, webhook real, troca de ciclo) | `[~]` | CR-30 | **09/12/2026, sandbox real (chave `$aact_hmlg`, webhook via túnel cloudflared):** checkout mensal 200; fatura paga com cartão de teste; webhook do Asaas chegou com o token e a assinatura virou `ACTIVE` (período 09/12/2026 a 08/01/2027); troca de ciclo com assinatura ativa devolve 409 sem criar outra no Asaas; `POST /billing/cancel` deixou a assinatura `INACTIVE`/`deleted` no Asaas e `CANCELED` aqui, com acesso até o fim do período. **Confirmado:** o Asaas exige `cpfCnpj` (CR-38). **Falta:** troca de ciclo antes de pagar (cancela a anterior?), `PAYMENT_OVERDUE`, estorno/chargeback (nomes de evento ainda só da documentação), Pix (sem chave Pix no sandbox) |
| `CR-33` | Configurar produção: `ASAAS_API_KEY`, `ASAAS_API_URL=https://api.asaas.com/v3` (o padrão é sandbox), `ASAAS_WEBHOOK_SECRET`, `ENV=production`, cadastrar o webhook no painel | `[ ]` | CR-32 | Sem isso o checkout recusa (503) ou cobra no ambiente errado |
| `CR-36` | Cliente Asaas reaproveitado por e-mail recebe CPF/telefone que faltavam | `[x]` | CR-32 | Achado no sandbox: a 1ª tentativa sem CPF criava o cliente sem CPF; depois disso **toda** assinatura era recusada ("é necessário preencher o CPF"), porque `create_or_get_customer` devolvia o cliente existente sem atualizar. `PUT /customers/{id}`; validado no sandbox real e em `tests/test_billing_review_2026_12_09.py::test_cliente_existente_sem_cpf_recebe_o_cpf` (falha sem a correção) |
| `CR-37` | Webhook `PAYMENT_CREATED` grava o link da fatura | `[x]` | CR-32 | O Asaas não devolve `invoiceUrl` ao criar a assinatura; o link só vem neste evento, que era ignorado. O checkout devolvia `invoice_url: null` e a cliente ficava sem como pagar. Só grava o link (status e período dependem de pagamento). `tests/test_billing_checkout_service.py::test_payment_created_guarda_link_da_fatura_sem_ativar`; link confirmado no Postgres após o webhook real |
| `CR-38` | CPF/CNPJ obrigatório na tela de planos | `[~]` | CR-32 | O Asaas recusa a assinatura sem ele, e a cliente via só "Não foi possível iniciar o checkout". `PlansPage.tsx` valida 11 ou 14 dígitos antes de enviar. `tsc` limpo; **tela não clicada**. Avaliar também 422 com mensagem clara no backend quando nem o payload nem `clinic.document` têm documento |
| `CR-39` | Checkout repetido devolve `first_due_date` no passado | `[x]` | — | Visto no sandbox: a repetição idempotente devolvia o `trial_ends_at` antigo. Agora usa a mesma regra da criação (`_first_due_date`). `test_checkout_repetido_nao_devolve_vencimento_no_passado`. **Limite:** num retry em outro dia, sem trial, o "amanhã" é recalculado (a data exata só existe no Asaas) |
| `CR-40` | Reassinar depois de cancelar: não cobrar de novo o período pago e continuar cancelável | `[x]` | CR-34 | **Code review 09/12.** O status ficava `CANCELED` e `cancel()` retornava cedo: ela era cobrada todo mês **sem conseguir parar**; e a 1ª cobrança caía amanhã, dentro do mês já pago. Agora a 1ª cobrança é o fim do período pago e o status volta a `ACTIVE`/`EXPIRED`/`TRIALING`. Testes em `test_billing_review_2026_12_09.py`; **sandbox real:** reassinatura com 1ª cobrança em 08/01/2027 (fim do período), cancelamento removeu a recorrência |
| `CR-41` | Trava de linha no checkout, cancelamento e webhook | `[x]` | — | Dois cliques simultâneos passavam juntos pela idempotência e criavam **duas assinaturas no Asaas**; a órfã cobrava e os webhooks dela eram ignorados. `SELECT … FOR UPDATE` + `populate_existing` (sem isso o identity map devolvia o valor de antes da espera). `test_trava_de_linha_real_e_releitura_do_valor_confirmado` contra o Postgres |
| `CR-42` | Recorrências órfãs no Asaas: `externalReference` + limpeza; criar antes de cancelar a anterior | `[x]` | CR-41 | Timeout/rollback depois do Asaas criar deixava uma assinatura cobrando sem registro aqui. A nova leva `externalReference` = id local; após criar, cancela órfãs e a anterior (nessa ordem); se a limpeza falha, desfaz a nova. Criar antes de cancelar também evita o retry devolver uma assinatura já cancelada. Filtro por `externalReference` validado no sandbox real |
| `CR-43` | Idempotência considera o cupom; cupom inválido não vira preço cheio | `[x]` | — | Duplo clique com cupom recriava a assinatura e **gastava o cupom duas vezes** (`FUNDADORA39` tem 20 usos). Cupom inexistente/recusado era ignorado e cobrava R$ 80 em silêncio; agora 409 com o motivo |
| `CR-44` | Só administradora (ou a única profissional da clínica) contrata/cancela o plano | `[x]` | — | Qualquer usuária da clínica cancelava o plano pago de todas. `require_billing_manager`; a exceção da profissional sozinha existe porque há autônomas com papel `user`. Testes de API contra o Postgres; front mostra o motivo do 403 em vez de "sessão expirou". **Tela não clicada** |
| `CR-45` | Período pago nunca recua; data de confirmação antes da de liquidação | `[x]` | — | O `PAYMENT_RECEIVED` do cartão chega ~30 dias depois com `paymentDate` = liquidação e recalculava o período. `test_received_atrasado_do_cartao_nao_mexe_no_periodo` |
| `CR-27` | Chamadas HTTP ao Asaas fora da transação | `[-]` | — | Seguram conexão do pool (tamanho 5) por até 20s. Mudança arquitetural |
| `CR-28` | Ref do projeto Supabase fixo em `core/config.py` | `[-]` | — | Workaround de deploy; mexer arrisca a conexão de produção |
| `CR-29` | `PlansPage.tsx` exibe valores via `money`/`formatBRL` | `[x]` | — | Era `Number` + `toFixed`; agora sem float. `tsc` e `vitest` verdes |

## Cuidados para quem continuar

- **Schema só por migration (Alembic).** O deploy já roda `alembic upgrade head` (Dockerfile) e o CI também; nunca rode DDL à mão. Migrations rodam como owner (`DATABASE_URL_MIGRATIONS`), que ignora RLS.
- Não há clientes ainda: `CR-24` (Redis) e `CR-25` (banco efêmero) perdem urgência; até haver escala, rodar **1 worker** (rate limit é em memória).
- O ruff reordenou imports em arquivos fora do escopo; ao commitar, usar `git add -p`.
- Mocks de `SessionRepository` precisam definir `_professional_id`, e o de `ProfessionalRepository`, `get_by_id().timezone` (ver `tests/test_session_service.py`).
- A mensagem 409 do agendamento público mantém o prefixo "Desculpe, este horário acabou de ser ocupado" — testes dependem do texto.
- Script de reprodução de `CR-01`: `/tmp/claude-1000/s/266346590891/scratchpad/repro_escalation.py` (cria e remove os próprios dados).
