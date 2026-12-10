# Handoff — pós code review (2026-12-06)

Estado do projeto ao fim da sessão do code review + correções + go-live de pagamentos + organização do repo.
Tracker detalhado das correções: [BACKLOG_CODE_REVIEW_2026-12-06.md](BACKLOG_CODE_REVIEW_2026-12-06.md) (IDs `CR-*`). Este documento diz **onde estamos e o que fazer a seguir**.

## Estado verificado (HEAD `e141323`, branch `main`, sem push)

| Verificação | Resultado |
|---|---|
| `cd backend && .venv/bin/pytest -q` | 432 passed (banco efêmero `estetica_test`) |
| `.venv/bin/ruff check .` | limpo |
| `cd frontend && npx tsc -b` | ok |
| `npx vitest run` | 28 passed |
| `git status` | limpo |

Nada foi enviado ao remoto: ~21 commits locais desde `7702207^`. **Revisar com `git log -p` antes do push.** Commits intermediários foram divididos por arquivo, não por trecho; só o `HEAD` foi verificado.

## O que mudou de estrutural (leia antes de mexer)

- **Schema só por migration** (`backend/alembic/versions/`, última: `0037`). O deploy roda `alembic upgrade head`. Nunca DDL à mão.
- **A suíte roda num banco efêmero** `estetica_test` (`backend/tests/conftest.py`), recriado a cada execução. `TEST_USE_DEV_DB=1` usa o banco do `.env`. O CI **não foi executado** com isso — ver `OPS-02`.
- **Paywall no servidor existe, mas está desligado** (`ENFORCE_SUBSCRIPTION=False`). Rotas de billing ficam fora dele de propósito (a cliente precisa conseguir pagar/cancelar).
- **Não há signup**: a linha em `subscriptions` nasce sob demanda (`get_or_create_subscription`, trial de 14 dias desde `clinic.created_at`).
- **Docs reorganizados**: `docs/produto/` (MVP, entrevista, requisitos), `docs/guias/`, `scripts/backup/`. A raiz tem só `CLAUDE.md`, `ENGENHARIA.md`, `README.md`, `docker-compose.dev.yml`.

## Antes de cobrar de verdade (depende do dono do projeto)

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `CR-32` | Smoke test no **sandbox do Asaas** | `[~]` | — | **09/12:** checkout, pagamento, webhook real até `ACTIVE`, 409 na troca de ciclo ativa e cancelamento no Asaas validados. Achados viraram `CR-36` a `CR-39`. Falta: troca de ciclo antes de pagar, `PAYMENT_OVERDUE`, estorno/chargeback, Pix. Ver `BACKLOG_CODE_REVIEW_2026-12-06.md` |
| `CR-33` | Variáveis de produção + webhook no painel | `[ ]` | CR-32 | `ASAAS_API_KEY`, `ASAAS_API_URL=https://api.asaas.com/v3` (**o padrão é sandbox**), `ASAAS_WEBHOOK_SECRET`, `ENV=production`. Sem chave, o checkout recusa (503) |
| `CR-20` | Ligar `ENFORCE_SUBSCRIPTION=true` | `[ ]` | CR-33 | Em dev, a clínica semeada (>14 dias) passaria a receber 402. Só ligar junto com `UX-02` |
| `OPS-01` | Confirmar `FORWARDED_ALLOW_IPS` em produção | `[ ]` | deploy | Atrás do proxy, o rate limit por IP pode valer para a plataforma inteira; checar nos logs que o IP real chega |
| `OPS-02` | Rodar o CI uma vez | `[ ]` | push | O job cria o banco `estetica_test` como `postgres`; se falhar, suspeitar de criação de banco ou grants de `estetica_app` (o erro do alembic agora aparece completo) |
| `OPS-03` | Clicar o cancelamento de assinatura contra a API real | `[~]` | CR-32 | A tela `CancelSubscriptionCard` só passou em `tsc`/`vitest` — "tela pronta" exige tela clicada **Parcial:** clicado no navegador com a API real e Asaas **simulado** (dev): checkout → webhook → ACTIVE → "Cancelar assinatura" → `POST /billing/cancel` 200 → CANCELED no Postgres. Falta repetir no sandbox do Asaas (`CR-32`). **09/12:** `POST /billing/cancel` validado contra o sandbox real (assinatura `deleted` no Asaas); ainda falta clicar o card na tela. |
| `OPS-04` | Rodar 1 worker até haver escala | `[ ]` | — | O rate limit é em memória por processo (`CR-24`) |

## Decisões de produto pendentes

| ID | Task | Status | Nota |
|---|---|:--:|---|
| `CR-21` | "Lucro realizado" derivado (sessões expiradas, custo real dos insumos) | `[ ]` | `net_profit`/`margin` são congelados (I3): **não mutar o campo**, criar valor derivado. Sugestão: esperar a primeira cliente usar o dashboard |
| `CR-24` | Rate limit em Redis | `[ ]` | Só com mais de um worker |
| `CR-27` / `CR-28` | Asaas fora da transação / ref do Supabase fixo em `core/config.py` | `[-]` | Adiados: mudança arquitetural / arrisca a conexão de produção |

## Backlog de UX/UI (novo — auditado só pelo código, nenhuma tela foi aberta)

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `UX-01` | `ConfirmDialog` único + trocar os 38 `alert()`/`confirm()` por ele e pelo `ToastContext` | `[~]` | — | Concentrados em `PatientPhotosGallery` (5), `PatientDetailPage` (4), `PatientLoyaltyTab`, `LoyaltyRewardsManager`, `SuperAdminClinicsPage`, `AdminUsersPage` (3 cada). Diálogos nativos quebram o visual e são ruins no celular, onde a profissional usa o app **Feito (tsc/lint/vitest ok, tela não clicada):** `ui/ConfirmDialog` (`confirmDialog()` promise) + `toast.error`; 0 `alert()`/`confirm()` restantes. |
| `UX-02` | Tela/tratamento do **402** ("assinatura inativa" com botão de pagar) + "Minha assinatura" no menu | `[x]` | — | **Bloqueia o `CR-20`**: sem isso a cliente veria erro genérico em cada tela. `/planos` e `/assinatura` hoje renderizam a mesma `PlansPage` **Feito (tsc/lint/vitest ok, tela não clicada):** 402 redireciona a `/assinatura?inativa=1` com aviso; o menu já tinha "Planos & Assinatura". Falta clicar com `ENFORCE_SUBSCRIPTION=true`. **Verificado no navegador (2026-12-06):** com `ENFORCE_SUBSCRIPTION=true` e usuário não-superuser de clínica expirada, `/pacientes` recebeu 402 e foi para `/assinatura?inativa=1` com o aviso (`returnTo=/pacientes` guardado). Superuser é isento (não testar paywall com ele). Detalhe: a PlansPage ainda diz "14 dias grátis" para quem já expirou. |
| `UX-03` | `React.lazy` por rota | `[~]` | — | 0 usos hoje; o `index.js` tinha 1,4 MB no `dist` de setembro (recharts + páginas de 600–1.100 linhas no carregamento inicial). Medir de novo com `npm run build` antes e depois **Feito (tsc/lint/vitest ok, tela não clicada):** `React.lazy` em 34 páginas; `index.js` 1,4 MB → 402 kB. |
| `UX-04` | Tokens de design (cores/espaçamento) no lugar de hex e `style={{}}` | `[~]` | — | `#64748b` ×34, `#dc2626` ×17; `ProcedureForm` 52 `style={{}}`, `PatientDetailPage` 40. Valores hardcoded não acompanham o tema escuro. Só vale ao tocar a tela **Parcial:** nova direção visual (sálvia + neutros quentes, Fraunces nos títulos, DM Sans no corpo, fontes locais via @fontsource) aplicada nos tokens globais de `index.css` (claro e escuro); gradientes/emojis removidos do dashboard e do banner. Falta migrar hex/`style={{}}` restantes e revisar as demais telas. **Atualização:** azul/índigo/verde vivo/vermelho hardcoded remapeados para sálvia e neutros quentes em ~70 arquivos; `accent-color` e links na cor de destaque; Cartão VIP sem o azul-marinho. Ainda há hex hardcoded (agora na paleta nova) e `style={{}}`; não há tokens para tudo. |
| `UX-05` | Quebrar arquivos gigantes | `[~]` | — | `WhatsAppCampaignsPage` 1.135 linhas (a tela que mais gera retenção), `VisualTimelineAgenda` 693, `PublicBookingPage` 688, `ProcedureForm` 660 **Parcial:** `WhatsAppCampaignsPage` 1.135 → 458 linhas (constantes, cartões, `TemplateFormModal` e `DispatchCampaignModal` em arquivos próprios; só moveu código). Conferido no navegador: abas e modal de novo modelo abrem, sem erro de console/API. Faltam `VisualTimelineAgenda`, `PublicBookingPage`, `ProcedureForm`. |
| `UX-06` | Acessibilidade das telas públicas (foco em modais, contraste) | `[x]` | — | Agenda pública e Cartão VIP são usados por pacientes, não pela profissional **Feito parcial (só tsc):** labels ligados aos inputs, cartão de procedimento acessível por teclado, `:focus-visible` global. Falta contraste e teste com leitor de tela. **Verificado (axe-core wcag2a/aa, 390px):** agenda pública, Cartão VIP e /privacidade sem violações; dashboard, retornos, pacientes, agenda e nova venda corrigidos até 0 (nome de link/select, contraste de texto muted/âmbar/rosa, `role` em ícone). Sem teste com leitor de tela real e sem anamnese pública. |
| `UX-07` | Capturas das telas principais contra a API real | `[~]` | — | Valida o que `UX-01`..`06` afirmam; hoje é só leitura de código **Parcial:** dashboard e retornos capturados a 390px contra a API real (Playwright + Chrome, `serviceWorkers:"block"` — o SW do PWA serve CSS antigo). Achados: banner de trial ocupava ~160px (corrigido); lucro do mês estava a ~55% da página (movido ao topo). Falta: demais telas e conferir dark mode. **Atualização:** também capturados (claro, e dashboard no escuro): procedimentos, nova venda, relatórios, agenda pública e Cartão VIP. Não capturados: login/landing (dev auto-loga), anamnese pública, estoque/financeiro/simulador (capturados mas não revisados). |

## Cuidados para quem continuar

- **Mocks de teste**: `SessionRepository` precisa definir `_professional_id`; `ProfessionalRepository`, `get_by_id().timezone` (ver `tests/test_session_service.py`).
- A mensagem 409 do agendamento público mantém o prefixo "Desculpe, este horário acabou de ser ocupado" — testes dependem do texto.
- O ruff reordena imports em arquivos fora do escopo; ao commitar, usar `git add -p`.
- `tests/test_supabase_auth_integration.py` bate no Supabase real; já falhou de forma intermitente por causa do serviço externo. Se falhar sozinho, rodar de novo antes de investigar.
- `tests/test_procedure_supplies.py` ainda usa `MagicMock` (BUG-05 parcial em `finished/BUGS_2026-09-09.md`).
- Comentários no código citam `frontend/BACKLOG.md` (não existe). Ruído antigo.
- `docs/superpowers/` (plano/spec da "fábrica de software") não foi tocado: decidir se fica.

## Ordem sugerida

1. `UX-01` e `UX-03` (mecânicos, baixo risco, ganho em todas as telas).
2. `UX-02` + `CR-32` + `CR-33` (em paralelo; juntos destravam o `CR-20`).
3. Piloto com a cliente zero a preço simbólico, acompanhando o primeiro ciclo (`OPS-03` junto).
4. `CR-21` só depois de a cliente usar o dashboard.
