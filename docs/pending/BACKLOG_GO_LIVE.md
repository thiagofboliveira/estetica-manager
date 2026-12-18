# Backlog — Go-Live: do MVP pronto ao primeiro uso real

**Produto:** Lumina Estética Manager · **Papel:** PO/PM · **Data:** 2026-09-04
**Branch:** `feature/mvp-release` · **Auditoria:** código e banco reais, não docs

> **O que este documento é.** O caminho mais curto entre "o produto funciona na minha
> máquina" e "uma esteticista usa isto no dia a dia dela". É um documento de **go-live**,
> não o backlog da versão completa — esse é o
> [`BACKLOG_VERSAO_COMPLETA.md`](BACKLOG_VERSAO_COMPLETA.md), que segue válido para depois.
>
> **Por que ele existe separado.** A auditoria desta data encontrou **cinco bloqueadores
> que impedem o primeiro login real** e que não estavam registrados em documento algum —
> incluindo um em que a senha do usuário é coletada pela tela e descartada silenciosamente
> pelo backend. Nenhum item do V1-V8 cobre isso, porque ninguém sabia que existia.

---

## 1. Veredito da auditoria

**O produto está pronto. O acesso ao produto não existe.**

| Camada | Estado | Evidência |
|---|---|---|
| Features do produto | ✅ **Pronto** | 257 testes passando · `tsc -b` limpo · **zero** rotas em placeholder · 20 rotas reais |
| Isolamento multi-tenant (11 tabelas) | ✅ **Sólido** | `FORCE ROW LEVEL SECURITY` confirmado em `pg_class` · `set_config` local + `RESET` no checkin do pool (`db/session.py:39-57`) |
| LGPD do paciente | ✅ **Real** | Anonimização/opt-out/portabilidade implementados e testados · consentimento enforçado no domínio (`opportunity_rules.py:145-148`), não só armazenado |
| **Autenticação** | ✅ **Fase 1 completa** | Supabase provisionado e testado (2026-09-04) · setup via convite, sem senha (2026-09-05) · CORS de produção · recuperação de senha. Só falta o cadastro público (`B-02`, deliberadamente adiado) e valores reais de deploy (`SUPABASE_SERVICE_ROLE_KEY`, `ALLOWED_ORIGINS`) |
| **Guard de produção** | ✅ **Fechado 2026-09-04** | `ENV` default agora `"production"`, sem fallback de segredo, com teste (`S-01a-d`) |
| **RLS das tabelas de plataforma** | 🔴 **Ainda ausente** | `users`, `clinics`, `professionals` com `relrowsecurity=f` e GRANT total (`S-02`) |
| Cobrança | ⚪ **Inexistente** | Zero `stripe|asaas|mercadopago` no backend |
| Observabilidade | 🔴 **Mock** | `logger.ts:2` declara-se *"Mock de telemetria / Sentry"* |

> **A ironia que a auditoria expôs:** o projeto tem disciplina de engenharia acima da média
> (invariantes testadas, RLS em três camadas, `Decimal` em todo caminho monetário, DPA que
> não mente) — e **nenhuma dessas defesas protege a porta de entrada**, que é onde o
> primeiro usuário real vai bater.

### 1.1 Correções ao que os docs afirmam

A skill `po-escopo` manda auditar antes de confiar. Auditei. Desta vez os docs erraram para
o lado **pessimista** — o inverso do histórico do projeto:

| Documento afirma | Realidade no código |
|---|---|
| `docs/README.md`: "L-3 · Nenhum Dockerfile de app, CI ou deploy" | ⚠️ **Parcial.** `backend/Dockerfile` e `backend/railway.json` **existem**. Falta CI e falta infra do frontend |
| `dev-backend/SKILL.md` citava "dívida conhecida: `query()` cru em `return_opportunity.py:82`" | ✅ **Dívida já paga** — o arquivo usa `select`/`aliased`/`_scoped()` do início ao fim. A nota já foi removida da skill nesta data |
| `docs/README.md:73` → `../BACKLOG.md` | ✅ **Corrigido nesta data.** O arquivo havia sido movido para `docs/finished/BACKLOG.md`, deixando o link quebrado |
| Nenhum documento menciona | 🔴 **A senha é descartada.** Ver B-01 |

---

## 2. Os cinco bloqueadores do primeiro login

Estes não são "melhorias". Enquanto qualquer um deles estiver aberto, **nenhuma
esteticista consegue entrar no sistema**, nem a cliente zero.

| ID | Bloqueador | Evidência | Por que bloqueia |
|---|---|---|---|
| `B-01` | ✅ ~~Senha é coletada e descartada~~ **Resolvido 2026-09-05** | Convite/magic-link via `app/core/supabase_admin.py`; `SetupWizardPage.tsx` sem campo de senha | Setup usa o UUID real do Supabase Auth; 6 testes cobrindo sucesso e rollback |
| `B-02` | 🔴 **Nenhum cadastro público** | Os 3 caminhos exigem privilégio preexistente: `POST /system/setup` falha se `count() > 0` (`system_service.py:31`); `POST /users` exige `AdminUser`; `POST /clinics` exige super-admin | A segunda profissional só entra se alguém rodar SQL ou logar como admin. Não há self-serve. **Deliberadamente adiado para a Fase 4** (§7) — não bloqueia a cliente zero |
| `B-03` | ✅ ~~Supabase nunca exercitado~~ **Resolvido 2026-09-04** | Projeto real provisionado, `.env`/`.env.local` atualizados, 4 testes de integração em `test_supabase_auth_integration.py` | Login real via Supabase + JWKS provado ponta a ponta, com teste automatizado (skip sem credencial, nunca falha) |
| `B-04` | ✅ ~~CORS ausente em produção~~ **Resolvido 2026-09-05** | `ALLOWED_ORIGINS` + `CORSMiddleware` habilitado em produção; 3 testes em `test_cors_production.py` | Fail-closed sem a variável — falta só o valor real quando o domínio existir |
| `B-05` | ✅ ~~Sem recuperação de senha~~ **Resolvido 2026-09-05** | `LoginPage.tsx` — botão abre form chamando `resetPasswordForEmail()` | Fluxo público do Supabase, sem `service_role` |

> **B-01 era o mais grave e o menos visível.** Um erro de tela seria descoberto no primeiro
> teste. Este falhava **silenciosamente e com feedback positivo**: a tela dizia que deu
> certo. A causa era uma assinatura de método que aceitava um parâmetro que o corpo
> ignorava — o tipo de defeito que nenhum teste pega porque não havia teste do fluxo de
> setup ponta a ponta. Corrigido: ver `B-01` na tabela do §5.

---

## 3. Os três bloqueadores de segurança

Não impedem o uso — **permitem o uso indevido**. A diferença importa: podem ir para
produção sem ninguém notar, e é exatamente isso que os torna piores.

| ID | Risco | Evidência | Consequência |
|---|---|---|---|
| `S-01` | 🔴 **Fail-open: `ENV` default é `development`** | `config.py:21`: `ENV: str = "development"` · segredo com fallback hardcoded em `main.py:59` **e** `security.py:40` (`"dev-secret-estetica-local-key-superadmin-2026"`) · **`ENV` não é definido no `Dockerfile` nem no `railway.json`** | Variável esquecida no painel de deploy ⇒ app sobe em modo dev ⇒ `POST /dev/login` **público** ⇒ token de 24h para `users[0]`, que num sistema criado via setup é o **superadmin** (`system_service.py:50`). Acesso total, sem senha, a quem adivinhar a URL |
| `S-02` | 🔴 **`users`, `clinics`, `professionals` sem RLS** | `pg_class` no banco real: `relrowsecurity=f` nas três · GRANT `SELECT,INSERT,UPDATE,DELETE` para a role da app · `UserRepository` **não herda** `TenantRepository` (`repositories/user.py:9`) e `list_all()` faz `select(User)` sem escopo | As **três** camadas de defesa ausentes simultaneamente na mesma tabela — exatamente o padrão que `repositories/base.py:9` rejeita por escrito ("RLS cobre o que escapar daqui"). Contido apenas por guard de rota. `test_isolation_generic.py` cobre só `patients` e `procedures` |
| `S-03` | 🟠 **`.gitignore` não ignora `.env`** | `.gitignore` tem 10 linhas, nenhuma cobrindo `.env`/`.env.local`. Os arquivos existem no disco | Estão fora do git **por sorte**. Um `git add -A` os commita. Já rodei `git add -A` nesta sessão — passou limpo porque o `.env` estava fora do padrão dos arquivos alterados, não porque havia proteção |

> `S-01` é o único item cuja falha é **silenciosa e catastrófica**. O default seguro é
> `ENV: str = "production"` — configuração ausente deve **negar**, não conceder. E a
> proteção precisa de **teste**, não de disciplina: hoje **zero dos 42 arquivos de teste**
> exercitam `ENV=production`.

---

## 4. Concorrência — o que a pesquisa mudou

Pesquisa de 2026-09-04 sobre o mercado brasileiro, incluindo o Belasis que você citou.

### 4.1 A faixa de preço real é mais baixa do que assumimos

| Produto | Entrada (1 prof.) | % do lucro da cliente zero | Trial |
|---|---:|---:|---|
| **Agendiva Solo** | R$ 39,90 | 5,0% | 14d, sem cartão |
| **Simples Agenda** | R$ 39,90 | 5,0% | **35 dias** |
| **Iter Clinic Solo** | R$ 69,00 | 8,6% | 14d + garantia |
| **Trinks Standard** | R$ 76,00 | 9,5% | **5 dias** |
| **Avec Começando** | R$ 88,90 | 11,1% | não público |
| **Belasis Lite** | R$ 99,00 | **12,4%** | não público |
| **Belasis Pro** | R$ 189,00 | **23,6%** | não público |
| Clínica nas Nuvens | R$ 499,00 | 62% | só demo |

Fontes: [Agendiva](https://agendiva.com.br/precos) · [Simples Agenda](https://www.simplesagenda.com.br/site/precos.php) · [Iter Clinic](https://www.iterclinic.com/) · [Trinks](https://negocios.trinks.com/planos/) · [Avec](https://negocios.avec.app/avec-planos) · [Belasis](https://www.belasis.com.br/precos) · [Clínica nas Nuvens](https://clinicanasnuvens.com.br/planos-e-precos/)

🔴 **O piso real do mercado para solo é R$ 39,90, não R$ 67.** O
`BACKLOG_VERSAO_COMPLETA.md` §5 propõe Essencial R$ 67 / **âncora R$ 127** / Clínica R$ 247.
O plano-âncora de R$ 127 seria o **2º mais caro** desta tabela para uma profissional que
lucra R$ 800/mês — consumiria **15,9%** do lucro dela. O Belasis, referência que você
trouxe, está no **teto** da faixa (R$ 99), não no meio.

**Custos escondidos do mercado** (oportunidade de contraste): Belle cobra WhatsApp
**R$ 229/mês** por fora, NF-e R$ 70, app R$ 150 ([fonte](https://www.bellesoftware.com.br/precos/)).
No Trinks, lembretes automáticos e fidelidade são add-ons. Se retenção é metade da nossa
proposta de valor, **o canal de retenção não pode ser add-on**.

### 4.2 O gap está confirmado, e é exatamente o nosso eixo

| Gap do mercado | Evidência | Nosso estado |
|---|---|---|
| 🎯 **Ninguém vende "lucro real por procedimento"** | O mercado entrega fluxo de caixa ("entrou R$ 200") e chama de financeiro. Custo de insumo + fixo rateado + margem unitária existe como **planilha e post de blog** — [Clínica nas Nuvens ensina por planilha](https://clinicanasnuvens.com.br/blog/precificacao-de-servicos-de-estetica/) | ✅ **Pronto e testado.** `calculate_sale()` puro, 5 configurações provadas |
| 🎯 **Retenção é lembrete, não fila de trabalho** | Todos fazem "lembrar do agendamento de amanhã". Ninguém responde **"quem devo chamar hoje porque não voltou"** | ✅ **Pronto.** `return_opportunities` + I6 |
| **Trial curto demais** | Trinks dá **5 dias**. Com ~10 atendimentos/mês, a cliente zero não completa um ciclo de uso nisso | ⚪ A definir (recomendação: 30d) |
| **Fidelidade punitiva** | Multa de 50–80% do saldo é o item mais reclamado no [Reclame Aqui do Trinks](https://www.reclameaqui.com.br/empresa/trinks/lista-reclamacoes/) — relato de R$ 360 de multa sobre plano de R$ 72 usado 1 mês. Belasis: 16 reclamações, **18 dias** de tempo médio de resposta | ⚪ Diferenciação de custo zero: "sem fidelidade" na página de preços |
| **Produto de equipe cobrado da solo** | Comissões, multi-unidade, controle de equipe: ela paga por complexidade que não usa | ✅ Nosso escopo já é solo-first |

**Table stakes que temos:** agenda, cadastro, pacotes/sessões, WhatsApp (via `wa.me`), fluxo de caixa.
**Table stakes que faltam:** anamnese/prontuário digital, fotos antes/depois, app mobile nativo (PWA cobre).

> ⚠️ **Não corra atrás das table stakes agora.** Anamnese e fotos são dado de saúde — mudam
> o regime jurídico (V8-06/V8-07 já registram os pré-requisitos). Entrar nessa corrida
> transforma o produto em "mais um sistema de gestão", onde competimos de frente com quem
> tem 5 anos de vantagem, e **apaga o único eixo em que somos únicos**.

### 4.3 Recomendação de preço

| Plano | Preço | Racional |
|---|---:|---|
| **Solo** | **R$ 39/mês** | Empata com o piso do mercado (R$ 39,90). 4,9% do lucro da cliente zero. **1 atendimento recuperado paga 2,7 meses** |
| **Solo anual** | R$ 390/ano (R$ 32,50/mês) | 2 meses grátis. Melhora caixa e reduz churn |
| ~~Âncora R$ 127~~ | — | 🔴 **Rejeitado.** 15,9% do lucro dela; 2º mais caro do mercado |

**Por que empatar com o piso e não cobrar prêmio:** nosso escopo é mais **estreito** que o
deles (sem estoque, sem comissões, sem prontuário). Não sustentamos prêmio por escopo — só
por **profundidade** no financeiro. Prêmio de preço com escopo menor é o caminho mais curto
para o churn.

**O argumento de venda, quantificado:**

| Preço | 1 atend. recuperado (R$ 107 de lucro) paga | Promessa |
|---:|---:|---|
| R$ 39 | **2,7 meses** | "Uma paciente que voltou paga o trimestre" — forte |
| R$ 99 (Belasis) | 1,1 mês | "Paga o mês" — frágil |

> 🔴 **Consequência de código imediata:** `attribution_service.py:16` tem
> `DEFAULT_SUBSCRIPTION_FEE = Decimal("97.00")` **hardcoded**, e esse número é o divisor do
> ROI **exibido à usuária** (`attribution.py:77`). Se o preço real for R$ 39, o produto
> informa um ROI **2,5× menor que o verdadeiro** — subestimando o próprio valor, e
> violando I7 (número exibido tem de ser o número real). Ver `G-09`.

---

## 5. Épicos de go-live

Ordem = prioridade real. IDs `B-*` (bloqueador), `S-*` (segurança), `G-*` (go-live).

### G1 — Destravar o primeiro login 🔴

Sem este épico não existe produto usável. É o caminho crítico inteiro.

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `B-01` | Corrigir o fluxo de senha do setup: criar o usuário no Supabase Auth com o mesmo UUID de `users.id`, ou **remover o campo de senha da tela** | `[x]` | B-03 | ✅ **Feito 2026-09-05.** Decisão tomada: convite/magic-link, não senha (User não tem `password_hash` de propósito, I2). Novo `app/core/supabase_admin.py` — único lugar do backend que toca `SUPABASE_SERVICE_ROLE_KEY` — chama `invite_user_by_email()` na Admin API; `system_service.setup_root()` não recebe mais `password`, usa o UUID retornado do Supabase como `User.id`/`Professional.id`; desfaz o convite (`delete_user`) se o resto da transação falhar, para não deixar usuário órfão no Supabase Auth. `SetupWizardPage.tsx` removeu o campo de senha e mostra "Convite enviado" em vez de navegar para `/login`. 6 testes novos/atualizados em `tests/test_super_admin.py` (mock do admin client). **Atualização 2026-09-05, `SUPABASE_SERVICE_ROLE_KEY` configurada e o fluxo exercitado de verdade contra o projeto real** (via `POST /super-admin/users`, que usa o mesmo `SupabaseAdminClient`): achado um bug real que o mock nunca pegaria — `invite_user_by_email()` chamava `POST /auth/v1/admin/invite` (404, path errado); o endpoint real do GoTrue é `POST /auth/v1/invite` **sem** `/admin` (confirmado por chamada direta à API). `delete_user()` está correto (`/auth/v1/admin/users/{id}`, com `/admin` — assimetria real da API do Supabase, não inconsistência nossa). Corrigido em `app/core/supabase_admin.py`; validado ponta a ponta: usuário criado, UUID batendo em Supabase Auth + `users` + `professionals`, convite recebido, limpo depois. `setup_root()` (o outro consumidor do mesmo `invite_user_by_email()`) se beneficia do mesmo fix automaticamente |
| `B-03` | Provisionar projeto Supabase real e exercitar o caminho JWKS ponta a ponta | `[x]` | — | ✅ **Feito 2026-09-04.** Projeto Supabase criado, usuário real de teste criado no Auth, `Clinic`+`User`+`Professional` vinculados ao mesmo UUID no Postgres local. Testado manualmente via `curl`: login real (`/auth/v1/token`) → GET e POST em `/api/v1/patients` com o token real, em `ENV=production` de verdade (backend temporário na porta 8011) — 201/200 nos casos válidos, 401 para token adulterado, 403 sem token |
| `B-03a` | Teste de integração do login real (não `/dev/login`) | `[x]` | B-03 | ✅ **Feito 2026-09-04.** `tests/test_supabase_auth_integration.py`, 4 testes — login real contra o Supabase Auth + chamadas autenticadas contra a API em `ENV=production` (recarrega os módulos via `importlib.reload`, mesma técnica de `test_env_production_guard.py`). Sem `SUPABASE_TEST_EMAIL/PASSWORD/ANON_KEY` no ambiente, **pula com skip, nunca falha** — mas nesta máquina as credenciais foram gravadas no `.env` local (fora do git), então a suíte completa roda com o caminho real sempre: **268 passed, 0 skipped** |
| `B-02` | `POST /signup` — cadastro público numa transação: `clinic` + `user` + `professional` + `financial_settings` (defaults §8.1) | `[~]` | B-01, B-03 | **Código pronto e testado no Postgres; falta o convite com o Supabase real.** `POST /api/v1/public/signup` (`app/api/v1/signup.py`, `services/signup_service.py`): numa transação cria `clinic` + `user` admin + `professional` e grava o aceite dos termos (G-10) com IP. `financial_settings` e a assinatura TRIALING nascem sob demanda (`get_or_create_default`, `get_or_create_subscription` conta os 30 dias de `clinic.created_at`): **teste sem cartão**. Sem senha (convite do Supabase, como B-01). **Idempotente:** lock por e-mail (`pg_advisory_xact_lock`) — sem ele, o duplo clique recebia o mesmo id do Supabase (HTTP 422 recupera o id) e o desfazer apagava a conta recém-criada; o teste de 3 envios simultâneos falha sem o lock. Mesma resposta 202 para e-mail novo e existente (não enumera). 10 testes em `test_public_signup.py`. Falta: 1 cadastro real em produção com `SUPABASE_SERVICE_ROLE_KEY` (o convite chegar e a senha ser criada) |
| `B-02a` | Tela de cadastro público | `[~]` | B-02 | **Tela `/cadastro` clicada contra a API real e o Postgres (2026-12-18), com Supabase falso.** Nome, clínica, e-mail, WhatsApp e aceite. CTAs da landing e o `/planos` de quem não está logado levam para ela (o `/planos` deixou de pedir CPF e forma de pagamento antes do teste); o login ganhou "Teste grátis por 30 dias". Mesma pendência do B-02 |
| `B-05` | Recuperação de senha (fluxo do Supabase) | `[x]` | B-03 | ✅ **Feito 2026-09-05.** `LoginPage.tsx:183` (âncora morta `href="#recuperar"`) virou botão que abre um formulário inline chamando `supabase.auth.resetPasswordForEmail()` — chamada pública do client (mesma anon key), sem `service_role`. Mesma mensagem de sucesso independente de o e-mail existir ou não (evita enumerar contas). `tsc -b` e lint limpos — **não testado manualmente ponta a ponta** (exigiria clicar e checar a caixa de e-mail) |
| `B-04` | `ALLOWED_ORIGINS` em `config.py` + CORS no caminho de produção | `[x]` | — | ✅ **Feito 2026-09-05.** `Settings.ALLOWED_ORIGINS` (lista separada por vírgula) + `allowed_origins_list`; `main.py` habilita `CORSMiddleware` em produção com essa lista (nunca `*`) — antes só existia em `ENV=development`. 3 testes novos em `tests/test_cors_production.py`: sem a variável não libera nenhuma origem (fail-closed, não fail-open), com a variável libera só os domínios listados, e nunca configura wildcard. **⚠️ Falta você definir o valor real** (`ALLOWED_ORIGINS=https://seu-dominio.com`) no ambiente de produção quando o frontend tiver um domínio — documentado em `.env.example` |

### G2 — Fechar o fail-open 🔴

Cada item aqui é uma falha que **não aparece em teste manual** — só em incidente.

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `S-01a` | `ENV: str = "production"` como default em `config.py` | `[x]` | — | ✅ **Feito 2026-09-04.** Default agora nega. Provado por `test_env_default_e_production_nao_development` (instancia `Settings(_env_file=None)` — o cenário real de deploy, sem `.env`) |
| `S-01b` | Remover os fallbacks hardcoded do `DEV_AUTH_SECRET` (`main.py`, `security.py`) — falhar ruidosamente se ausente em dev | `[x]` | — | ✅ **Feito 2026-09-04.** `_decode_dev()` levanta 500 e o boot em dev levanta `RuntimeError`. 2 testes, incluindo varredura textual provando que a string do segredo não existe mais em `app/` |
| `S-01c` | `ENV=production` explícito no `Dockerfile` e `railway.json` | `[x]` | — | ✅ **Feito 2026-09-04.** `ENV=production` no bloco `ENV` do Dockerfile. **Bônus:** removido o BOM (`efbbbf`) de `Dockerfile` **e** `railway.json` — confirmado com `xxd`, era risco de parser (o `G-02` previa isso) |
| `S-01d` | ⛔ **Teste provando que `/dev/login` e `/dev/impersonate` retornam 404 com `ENV=production`** | `[x]` | S-01a | ✅ **Feito 2026-09-04.** `tests/test_env_production_guard.py`, 7 testes. Inclui varredura do router inteiro (pega `/dev/*` novo que alguém adicione sem guard) e contraprova de que `/health` continua público — o Railway depende dele |
| `S-02a` | RLS + policy em `users`, `clinics`, `professionals` | `[x]` | — | ✅ **Feito 2026-09-05.** Migration `0016` aplicando `ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY` em `clinics`, `users`, `professionals` e `terms_acceptances`. `db/session.py` atualizado para: (1) setar `app.professional_id` e consultar/setar `app.clinic_id` em `_set_tenant()`; (2) setar `app.bypass_tenant = 'true'` em `unsafe_session_without_tenant()`; (3) resetar os três GUCs no checkin do pool. Proteção ativa no Postgres para a role `estetica_app`. |
| `S-02b` | `UserRepository`/`ClinicRepository` com escopo de clínica | `[x]` | S-02a | ✅ **Feito 2026-09-05.** `UserRepository` e `ClinicRepository` atualizados para aceitar `clinic_id: UUID | None` com filtros explícitos em `list_all()`, `get_by_id()`, `count()`, e validação contra gravação cross-tenant em `add()`. Em `deps.py`, `get_user_service` e `get_clinic_service` injetam o `clinic_id` do profissional autenticado. |
| `S-02c` | Teste de isolamento cross-tenant para `users`/`clinics`/`professionals` | `[x]` | S-02a | ✅ **Feito 2026-09-05.** Criado `tests/test_isolation_platform.py` cobrindo duas clínicas e dois tenants distintos: provado que profissional Alfa não vê clínica Beta, nem usuários Beta, nem profissionais Beta (via Repo e via query crua no Postgres com RLS), provado bloqueio de escrita cross-tenant, e provado que `checkin` do pool zera os GUCs sem vazamento. Todos os 293 testes do backend passando. |
| `S-03` | `.env`, `.env.*` no `.gitignore` da raiz | `[x]` | — | ✅ **Feito 2026-09-04**, com correção da auditoria: `backend/.gitignore:2` e `frontend/.gitignore:27` **já protegiam** — a auditoria olhou só o da raiz e superestimou o risco. A adição na raiz é defesa em profundidade, com exceção `!.env.example` para não deixar de versionar os templates |
| `S-04` | Rate limit em `/signup`, `/login` e `/system/setup` | `[~]` | B-02 | ✅ **`/system/setup` feito 2026-09-05** — `InMemoryRateLimiter` generalizado para chave `str` (IP), 5 chamadas/hora, testado. `/login` não se aplica (é o Supabase Auth, não nosso backend). ✅ **`/public/signup` feito 2026-12-18** — mesmo padrão, 5/hora por IP, testado em `test_public_signup.py`. ⚠️ Ainda **in-memory por processo** — só vale com 1 worker (`railway.json` sobe 1, funciona por acidente de config, documentado no código) |

### G3 — Produção mínima 🟠

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `G-01` | Host do frontend + **rewrite de SPA** | `[x]` | B-04 | ✅ **Feito 2026-09-05.** Configurado para múltiplos provedores: `frontend/public/_redirects` (Netlify, Cloudflare Pages, Render), `frontend/vercel.json` (Vercel) e `frontend/nginx.conf` + `frontend/Dockerfile` (deploy conteinerizado em Railway, Render, etc com Nginx alpine). F5 em qualquer rota de SPA redireciona para `index.html` com status 200 |
| `G-02` | Endurecer o `Dockerfile`: `USER` non-root, remover `gcc` do layer final, remover BOM da linha 1 | `[x]` | — | ✅ **Feito 2026-09-05.** Multi-stage (`builder`+`runtime`): `gcc`/`libpq-dev` só no estágio de build, runtime usa `libpq5` (lib C sem o `-dev`). `useradd app` + `USER app` no runtime. BOM já tinha sido removido em `S-01c`. **Bug real encontrado ao testar o build:** `httpx` (usado por `app/core/supabase_admin.py`, código de produção do `B-01`) estava em `[project.optional-dependencies].dev` — o Dockerfile instala sem esse extra, então o build antigo **quebraria em produção** com `ModuleNotFoundError`. Corrigido: `httpx` movido para as dependências principais. Verificado com `docker build` real: import do app funciona com env vars mínimas, `whoami` confirma usuário `app` (não root), `gcc` ausente no runtime final |
| `G-03` | CI: `pytest` + `ruff` + `tsc -b` + `lint` em PR | `[x]` | G-04 | ✅ **Feito 2026-09-05.** Workflow `.github/workflows/ci.yml` criado cobrindo backend (Postgres 16 de serviço, criação de roles/grants, alembic upgrade head, ruff check e pytest -q com 286 testes) e frontend (Node 22, npm ci, tsc -b, oxlint, vitest e vite build). Removido `@oxlint/binding-win32-x64-msvc` de package.json (V1-03) para não quebrar runners Linux |
| `G-04` | Corrigir os 7 erros de `ruff` (E402) | `[x]` | — | ✅ **Feito 2026-09-04.** Imports de `main.py` movidos ao topo; `RECENT_TICKET_MONTHS` estava **no meio do bloco de imports** do `dashboard_service.py` e foi movida para depois. **O gate `pytest -q && ruff check .` agora passa limpo: 264 testes, 0 erros de lint** |
| `G-05` | CI: migration nova sem RLS falha o build | `[x]` | G-03, S-02a | ✅ **Feito 2026-09-05.** O teste `test_toda_tabela_com_professional_id_tem_rls_nas_migrations` em `test_architecture.py` agora roda automaticamente no CI configurado em `.github/workflows/ci.yml`. Toda nova migration com `professional_id` sem RLS/policy quebra o build no GitHub Actions |
| `G-06` | `/health` verificar o banco | `[x]` | — | ✅ **Feito 2026-09-05.** `SELECT 1` via `unsafe_session_without_tenant` (sem tenant, sem dado de negócio) — falha vira 503, não mais 200 cego. 2 testes (`test_health_checks_database.py`), incluindo banco indisponível mockado |
| `G-07` | Backup automático **com restore testado** | `[x]` | — | ✅ **Feito 2026-09-05.** Scripts auditados criados em `scripts/backup/` (`backup.sh` com dump custom -Fc e hash SHA256, `restore.sh` com validação de checksum e `verify_backup_restore.sh`). Executada validação completa contra o Postgres: backup $\rightarrow$ criação de banco temporário $\rightarrow$ restore $\rightarrow$ auditoria comparativa de todas as 15 tabelas (100% de integridade) $\rightarrow$ validação de RLS ativo pós-restore $\rightarrow$ drop do banco de teste. Teste automatizado de integração adicionado em `tests/test_backup_restore.py` (2 passed) |
| `G-08` | Sentry (ou equivalente) no backend e frontend | `[x]` | — | ✅ **Feito 2026-09-05.** Integrado `sentry-sdk[fastapi]` no backend (inicialização segura com `send_default_pii=False`, fail-safe sem DSN) e `@sentry/react` no frontend. Conectado ao `GlobalErrorBoundary` e ao cliente de telemetria `logger.ts` (substituindo o antigo mock). Teste automatizado de integração em `test_sentry_integration.py` provando que não falha sem DSN e configura proteções LGPD quando ativo. |
| `G-08a` | `GlobalErrorBoundary` cobrir as rotas públicas | `[x]` | — | ✅ **Feito 2026-09-05.** `router.tsx` reestruturado: `GlobalErrorBoundary` agora é o elemento raiz de toda a árvore (incluindo `/`, `/login`, `/setup`, `/como-calculamos`), `RequireAuth` ficou só no nível interno que já exigia autenticação. `GlobalErrorBoundary` ganhou fallback `<Outlet />` (antes só renderizava `children` explícito, incompatível com uso como elemento de rota puro). Verificado: `tsc -b` limpo, `npm run build` gera a mesma árvore de assets, lint sem warnings novos. **Não verificado via browser real** (sem Playwright nesta sessão) — a mudança é estrutural de aninhamento, não de lógica de proteção de rota |
| `G-09` | 🔴 `DEFAULT_SUBSCRIPTION_FEE` vir de configuração, não hardcoded | `[x]` | §4.3 | ✅ **Feito 2026-09-05.** Nova coluna `financial_settings.subscription_fee` (migration `0012`, `NUMERIC(12,2)`, default de migração `39.00` — valor técnico, não o preço oficial, até existir tabela de assinatura real no V2). `AttributionService.get_roi()` lê `FinancialSettingsService.get_or_create_default().subscription_fee` em vez da constante `DEFAULT_SUBSCRIPTION_FEE=97.00` que foi removida. Confirmado com a API real rodando: `GET /dashboard/roi` agora devolve `"subscription_fee": "39.00"` |
| `G-10` | Política de Privacidade e Termos publicados + aceite registrado | `[x]` | — | ✅ **Feito 2026-09-05.** Migration `0015` criando tabela imutável `terms_acceptances` (LGPD append-only com `user_id`, `terms_version`, `ip_address`, `user_agent`, `accepted_at`) e colunas `terms_accepted_at`/`terms_version` em `users`. Novo endpoint `POST /api/v1/users/me/accept-terms` e campo `@computed_field terms_accepted` no `UserOutput`. No frontend: páginas públicas `/termos` e `/privacidade` (baseadas no `docs/LGPD_CONTRATO_OPERADOR.md`), links no login, e modal bloqueante `TermsAcceptanceModal` em `RequireAuth.tsx` impedindo uso sem aceite formal prévio. Testes de integração em `test_terms_acceptance_integration.py` |
| `G-16` | Configurar SMTP customizado no Supabase (Resend/SES/SendGrid) | `[ ]` | — | 🟡 **Achado 2026-09-05, testando `B-01`/o fix de convite.** O e-mail embutido do Supabase (free tier) tem limite baixo (~poucos por hora) — bati em `HTTP 429 over_email_send_rate_limit` criando poucos usuários de teste em sequência. Afeta convite de novo usuário **e** recuperação de senha (`B-05`), mesma cota. Não bloqueia a cliente zero sozinha, mas qualquer pico (2-3 clínicas se cadastrando na mesma hora, ou várias recuperações de senha) vai devolver 429 pro usuário sem aviso claro na tela. Configurar em Project Settings → Authentication → SMTP Settings; a maioria dos provedores tem tier grátis de milhares de e-mails/mês |

### G4 — Prova de valor antes de cobrar 🟠

O `BACKLOG_VERSAO_COMPLETA.md` acerta ao pôr uma porta de decisão antes do billing. Esta
auditoria **reforça e corrige** essa porta.

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `G-11` | 🎯 **Medir no-show evitado na atribuição** | `[x]` | — | ✅ **Feito 2026-09-05.** `SessionRepository.list_no_show_avoided_in_period()` — sessões com `confirmed_at` preenchido (passaram pelo fluxo anti-no-show) e `status=COMPLETED`, valor via `SaleItem.unit_price` (I5). `AttributionResult` ganhou `no_show_avoided_count`/`no_show_avoided_revenue`, **campos separados** de `attributed_revenue` (nunca somados, nunca entram no `roi_ratio` — reativação e no-show evitado são mecanismos diferentes, ver §6). `GET /dashboard/roi` expõe os dois. 4 testes de domínio puro + 3 de integração real (`test_no_show_avoided_integration.py`). Confirmado com a API real: `"no_show_avoided_count": 3, "no_show_avoided_revenue": "840.00"` |
| `G-12` | Import gerar oportunidades de retorno retroativas | `[x]` | — | ✅ **Feito 2026-09-05.** Migration `0014` (`return_opportunities.source`, default `'SYSTEM'`, indexado). `PatientBatchImportRequest` aceita `default_procedure_id` e `generate_return_opportunities`; `PatientService.batch_import` gera `ReturnOpportunity` (source=`'IMPORT'`, status=`OPEN`, due_date retroativo/hoje) no ato do cadastro, dando fila no dia 1. `ReturnOpportunityRepository.list_attributed()` filtra explicitamente `opp.source != 'IMPORT'`, garantindo que oportunidades importadas **nunca** inflem a receita atribuível do software (§18.1). Na UI (`PatientImportPage.tsx`), etapa de revisão permite selecionar procedimento e etapa final exibe contador de retorno com botão direto para "Quem Chamar Hoje". 2 testes novos em `test_patient_import.py` (unit + integração Postgres) |
| `G-13` | Tabela `events` append-only + eventos de ativação | `[x]` | — | ✅ **Feito 2026-09-05, escopo parcial deliberado.** Migration `0013` (RLS completo, mesmo padrão das 11 tabelas de tenant — `ENABLE`+`FORCE`+policy+GRANT+índice) + `app/domain/events.py` (catálogo fechado `EventName`, StrEnum) + `EventRepository` (append-only, sem update/delete) + `EventService.track_first()` (idempotente, nunca derruba o fluxo principal se falhar). Conectado em 3 rotas (não nos services, para não alterar assinaturas testadas): `POST /procedures` → `first_procedure_created`, `POST /sales` → `first_sale_recorded` (só em criação genuína, não em resposta idempotente), `POST /patients/import` → `first_patient_imported`. 2 testes de integração real, confirmando idempotência. **Fora de escopo de propósito:** visão cross-clínica do super-admin (funil agregado entre TODAS as clínicas) — esbarra no mesmo problema de RLS por `clinic_id` não resolvido em `S-02a`; conectar isso antes seria testar a decisão arriscada num lugar novo em vez de resolvê-la na raiz |
| `G-14` | Instrumentar time-to-value (signup → 1º lucro na tela) | `[ ]` | G-13, B-02 | Meta: **< 10 min**. Se passar, corrigir onboarding antes de qualquer feature nova. **Ainda bloqueado por `B-02`** (cadastro público, deliberadamente adiado) — não há "signup" para cronometrar até existir |
| `G-15` | Onboarding aceitar "não sei agora" em toda pergunta | `[ ]` | — | Salva default e marca como estimativa (I7). Onboarding abandonado é pior que número aproximado. **Auditado 2026-09-05: não iniciado.** `OnboardingChecklist.tsx` de hoje é um checklist passivo de progresso (links para telas), não um wizard de perguntas — não existe nenhum fluxo de "pergunta com opção não sei" para adaptar. Implementar isso do zero é uma feature de UI nova, não um ajuste pontual; requer decidir o desenho da tela com o usuário antes de codar |

> 🔴 **A porta de decisão, corrigida.** O `BACKLOG_VERSAO_COMPLETA.md` §4 Fase C manda medir
> "receita atribuível > mensalidade pretendida". Com `G-09` corrigido e o preço a R$ 39, a
> barra cai de R$ 97 para R$ 39/mês de receita atribuível — **um único atendimento
> recuperado por trimestre já a supera.** A porta continua válida; ela só ficou muito mais
> fácil de passar, e isso é resultado de precificar contra o mercado real em vez de contra
> uma aspiração.

### G5 — Cobrança 🟢 (só depois da porta)

Mantém-se **integralmente** o épico `V2` do
[`BACKLOG_VERSAO_COMPLETA.md`](BACKLOG_VERSAO_COMPLETA.md) (20 tasks, V2-01 a V2-20), com
duas correções desta auditoria:

| Correção | O quê |
|---|---|
| **Preço** | V2-14 usa a tabela §5 do doc antigo (R$ 67/127/247). Substituir pela §4.3 deste documento (R$ 39 solo) |
| **Fee do ROI** | `G-09` é **pré-requisito** de V2: a mensalidade tem de vir da assinatura real, não de constante |

> ⛔ **Não construa cobrança antes da porta do G4.** São 4-6 semanas de trabalho. O produto
> já tem o instrumento para medir disposição a pagar (`<ROICard />` + atribuição
> conservadora) — use-o antes de investir.

---

## 6. Onde está o dinheiro — e o que o produto não vê

Cruzamento da economia real da cliente zero ([`ENTREVISTA.md`](../produto/ENTREVISTA.md) Bloco 5)
com o que o código mede hoje.

**Base:** bruto ~R$ 2.100/mês · custo R$ 1.300 · **lucro R$ 800** · ~10 atendimentos ·
ticket R$ 280 · no-show ~20% · margem implícita **38%**.

| Fonte de perda | Valor/mês | O produto tem a feature? | **O produto mede?** |
|---|---:|---|---|
| **No-show** (2 atend. × R$ 280) | **R$ 560** | ✅ `GET /sessions/unconfirmed` + `<NoShowAlert />` | 🔴 **NÃO** — `attribution_service.py` não tem nenhuma referência a `NO_SHOW` |
| **Não-retorno** (1 paciente reativada) | R$ 280 | ✅ `return_opportunities` | ✅ Sim — `list_attributed`, janela 21d |

🔴 **O maior alvo econômico do produto é invisível para o próprio produto.** A feature
anti-no-show existe e funciona; a medição dela não. Consequências:

1. **A prova de valor demora mais do que precisa.** O no-show dá evidência em **semanas**
   (ela vê a paciente confirmar). A retenção dá em **meses** — o intervalo natural da
   limpeza de pele é longo, conforme a própria entrevista. Medindo só retenção, a porta do
   G4 leva um ciclo inteiro a mais para fechar.
2. **O ROI exibido subestima o produto duas vezes:** divide por R$ 97 em vez de R$ 39
   (`G-09`) **e** ignora metade da receita recuperada (`G-11`).

> Este é o mesmo padrão que o `BACKLOG_VERSAO_COMPLETA.md` §2 chamou de ironia (L-4: mede o
> ROI dela com rigor, não mede nada de si). A auditoria mostra que é pior: ele mede o ROI
> dela **incompleto**, e o número incompleto aparece na tela — o que I7 proíbe.

---

## 7. Roadmap

Premissa: dev solo, 10-15h/semana. Cada porta é literal: não avance sem passá-la.

```text
FASE 0 — Higiene barata  ✅ CONCLUÍDA em 2026-09-04
├── S-01a  ENV default = production           ✅
├── S-01b  remover fallback do segredo        ✅
├── S-01c  ENV=production no deploy + BOM     ✅
├── S-01d  teste do guard (7 testes)          ✅
├── S-03   .gitignore                         ✅ (já protegido em backend/ e frontend/)
├── G-04   7 erros de ruff                    ✅
└── docs   link ../BACKLOG.md + dívida paga   ✅
   ▸ Porta: ✅ `pytest -q && ruff check .` → 264 passed, All checks passed

FASE 1 — Primeiro login real  ✅ CÓDIGO COMPLETO em 2026-09-05
├── B-03 → B-03a   ✅ Supabase provisionado e TESTADO (2026-09-04)
├── B-01           ✅ convite/magic-link, sem senha (2026-09-05)
├── B-04           ✅ CORS de produção, fail-closed sem config (2026-09-05)
├── S-01c → S-01d  ✅ ENV no deploy + teste do guard (2026-09-04)
└── B-05           ✅ recuperação de senha via Supabase (2026-09-05)
   ▸ Porta: você faz logout, esquece a senha, recupera, e entra de novo — em produção
   ⚠️ FALTA SÓ VOCÊ: definir SUPABASE_SERVICE_ROLE_KEY e ALLOWED_ORIGINS no
      ambiente de produção quando o domínio do frontend existir (§13) —
      nada disso pode ser decidido ou testado sem uma conta/domínio real

FASE 2 — Produção  ✅ CONCLUÍDA em 2026-09-05
├── G-01           ✅ host do front + rewrite de SPA (2026-09-05)
├── G-02           ✅ Dockerfile endurecido non-root (2026-09-05)
├── G-06           ✅ /health checando o banco (2026-09-05)
├── G-08 → G-08a   ✅ Sentry (back e front) + boundary nas rotas públicas (2026-09-05)
├── G-07           ✅ backup COM restore testado e auditado (2026-09-05)
└── G-03 → G-05    ✅ CI completo no GitHub Actions com gate de RLS (2026-09-05)
   ▸ Porta: a cliente zero usa pelo celular, em produção, e um erro dela te notifica

FASE 3 — Cliente zero real (30-60 dias)
├── G-09  fee do ROI vem de config       ← corrige número exibido (I7)
├── G-11  medir no-show evitado          ← 🎯 o maior alvo, hoje invisível
├── G-12  import retroativo              ← valor no dia 1
├── G-13 → G-14  eventos + time-to-value
└── G-15  onboarding tolerante
   ▸ 🔴 PORTA DE DECISÃO: receita atribuível (reativação + no-show evitado) > R$ 39/mês?
      ├── NÃO → PARE. Reformule a proposta. Não construa cobrança
      └── SIM → siga

FASE 4 — Self-serve e cobrança (4-6 semanas)
├── B-02 → B-02a  signup público
├── S-04          rate limit nas rotas públicas
├── G-10          termos + política + aceite
└── V2 completo (BACKLOG_VERSAO_COMPLETA.md), com preço da §4.3
   ▸ Porta: uma colega dela assina sozinha, paga, e você não toca em nada

FASE 5+ — V5 a V8 do BACKLOG_VERSAO_COMPLETA.md
```

### Por que `B-02` (signup) está na Fase 4 e não na 1

Contra-intuitivo, mas deliberado: **a cliente zero não precisa de signup público.** A conta
dela pode ser criada manualmente, uma vez. Signup só é indispensável quando a **segunda**
profissional entra sozinha — o que só faz sentido depois de a porta da Fase 3 provar que
alguém paga. Construir self-serve antes disso é construir para uma demanda hipotética.

O que a cliente zero precisa da Fase 1 é conseguir **logar e recuperar a senha**. Nada mais.

---

## 8. Riscos

| Risco | Prob. | Impacto | Mitigação |
|---|:--:|:--:|---|
| **`ENV` esquecido em produção** ⇒ `/dev/login` público ⇒ superadmin sem senha | **Média** | 🔴 **Fatal** | `S-01a`+`S-01c`+`S-01d`. Vazamento cross-clínica = fim do produto |
| **B-01 descoberto pela cliente zero** e não por nós | **Alta** | Alto | É o primeiro clique dela. Falha com feedback positivo ("Criando conta...") — o pior tipo |
| `users`/`clinics` sem RLS e sem escopo de repo | Média | 🔴 Alto | `S-02a-c`. Única camada de defesa hoje é guard de rota |
| **Preço a R$ 127 afasta o público real** | **Alta** | Alto | §4.3. 16% do lucro dela; 2º mais caro do mercado |
| ROI exibido menor que o real ⇒ ela não vê valor e cancela | Média | Alto | `G-09`+`G-11`. O produto se subestima em 2 dimensões |
| Backup nunca restaurado | Média | 🔴 Fatal | `G-07` exige evidência de **restore**, não de configuração |
| Perseguir table stakes (anamnese, fotos) e apagar o diferencial | Média | Alto | §4.2. Dado de saúde muda regime jurídico (V8-06/07) |
| Cliente zero é família ⇒ viés de complacência | **Certa** | Alto | Medir uso e receita atribuível, nunca satisfação declarada. Cobrar da 2ª cedo |
| Construir billing antes da porta da Fase 3 | Média | Alto | 4-6 semanas em risco |
| Dev solo esgota antes de monetizar | Média | Alto | Roadmap corta escopo, nunca prazo |

---

## 9. Definition of Done

Herdada do projeto, com uma adição que esta auditoria tornou necessária:

- [ ] Teste automatizado cobre o caminho principal
- [ ] Nenhuma invariante de [`ENGENHARIA.md`](../../ENGENHARIA.md) violada
- [ ] Se toca dinheiro: passa na matriz de 5 configurações
- [ ] Se toca dado de paciente: respeita RLS e foi testado cross-tenant
- [ ] Rodou contra a API/banco real, **não mock**
- [ ] Se toca cobrança: webhook idempotente e assinatura do provedor verificada
- [ ] 🆕 **Se toca autenticação ou o guard de `ENV`: existe teste que prova o comportamento
      em `ENV=production`.** Adicionado porque `B-01` e `S-01` passaram por toda a
      construção do MVP sem que nada os detectasse
- [ ] 🆕 **Se toca superfície pública: existe consentimento registrado e rate limit testado.**
- [ ] 🆕 **Nenhum `[x]` novo sem ID de task existente em `docs/`.**


---

## 10. Métricas de go-live

| Métrica | Meta | Como medir |
|---|---:|---|
| Signup → primeiro lucro na tela | **< 10 min** | `G-14` |
| Login real (não `/dev/login`) funciona em produção | Sim/Não | Porta da Fase 1 |
| Restore de backup testado | Sim/Não | `G-07` — evidência, não configuração |
| Receita atribuível/mês (reativação **+ no-show evitado**) | **> R$ 39** | `G-11` + `G-09` |
| Erros de produção que chegam a alguém | 100% | `G-08` |
| `pytest -q && ruff check .` limpo | Sim | `G-04` |

---

## 11. Princípio de produto (inalterado)

> Isso ajuda a profissional a **ganhar mais dinheiro**, **perder menos dinheiro**,
> **economizar tempo**, ou **reter mais pacientes**? Se não → provavelmente não pertence
> ao produto agora.

**Corolários, com o desta auditoria:**

1. Um número errado é pior que nenhum número. (I7)
2. A regra da primeira cliente não é a regra do produto.
3. Um sistema que não se mede não pode ser melhorado. (L-4)
4. 🆕 **Configuração ausente deve negar, não conceder.** Um default permissivo é uma falha
   de segurança esperando por um deploy distraído. (`S-01`)
5. 🆕 **Preço se define contra o mercado real, não contra a aspiração de receita.** A faixa
   era R$ 39–99; propusemos R$ 127 sem ter olhado.
