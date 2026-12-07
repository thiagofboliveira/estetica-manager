# Backlog — Prova de valor com a cliente zero (dez/2026)

> **Por que este documento existe.** Em 06/12/2026 o produto tinha 43 rotas, 28 módulos de API
> (anamnese, fotos, estoque, Clube VIP, campanhas, simulador, IA) e **nenhuma evidência de uso real
> em produção**. A porta da Fase 3 do [`BACKLOG_GO_LIVE.md`](BACKLOG_GO_LIVE.md) ("receita atribuível
> > preço?") nunca foi cruzada. Este backlog troca construção por medição: colocar a cliente zero em
> produção, atacar a maior perda dela (no-show, ~R$ 560/mês, [`ENTREVISTA.md`](../produto/ENTREVISTA.md)
> Bloco 5) e decidir com números.
>
> **Regra deste ciclo:** nenhuma funcionalidade nova fora desta tabela até a porta `PV-GATE`.

## Concorrência que embasa as decisões (pesquisa de 06/12/2026)

| Produto | Solo | Relevante para nós |
|---|---:|---|
| [Agendiva Solo](https://www.capterra.com/p/10046816/Agendiva/) | R$ 39,90 | Lembrete **automático** de WhatsApp 24h antes e anamnese com assinatura já no plano de entrada |
| [Trinks](https://www.harmonyapp.com.br/melhores-sistemas-para-clinica-de-estetica) | R$ 55–110 | Lembretes e fidelidade são adicionais pagos; multa de fidelidade é a reclamação mais comum |
| [Booksy](https://biz.booksy.com/pt-br/pricing) | R$ 99,99 | Comissão de 30% na 1ª visita de cliente novo (Boost) |
| Caderno + WhatsApp | R$ 0 | O concorrente real. Vence por inércia; só perde para *time-to-value* |

Nosso eixo único segue sendo **lucro real por procedimento** e **"quem chamar hoje"**. Ninguém da
tabela entrega isso; todos entregam agenda e lembrete.

## Tasks

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `PV-01` | Paciente confirma a presença pelo link do lembrete (`/confirmar/:token`) | `[x]` | — | **Maior alavanca de dinheiro:** no-show ~20% = ~R$ 560/mês. Hoje a paciente remarca/cancela pelo link, mas **não confirma**; a confirmação é um clique manual da profissional. Link assinado (HMAC, `LINK_SIGNING_SECRET`) porque `sessions` não tem bypass de RLS — não afrouxar o isolamento. Registra `confirmed_via = PATIENT`, que é a métrica do próprio recurso |
| `PV-02` | Definir `LINK_SIGNING_SECRET` no Render | `[x]` | PV-01 | Sem a variável, o lembrete sai sem link (cai no texto antigo) e a rota pública responde 503. Falha fechada, nunca link forjável |
| `PV-03` | Cliente zero em produção: conta, ~15 pacientes importadas, procedimentos com custo | `[ ]` | — | **Confirmado pelo fundador em 06/12: ela vai usar a produção.** Cupom `FUNDADORA39` para o checkout dela. Sem uso real, toda decisão abaixo é palpite. Importação assistida (`AI-08`) já existe |
| `PV-04` | Visão do fundador: eventos de ativação de todas as clínicas | `[ ]` | — | A tabela `events` registra `first_sale_recorded` etc., mas ninguém consegue ver. Cross-clínica esbarra em RLS (nota do `G-13`): começar por um script SQL somente leitura, como owner, fora da API |
| `PV-05` | Menu enxuto para a profissional solo | `[x]` | — | 14 itens para quem faz ~10 atendimentos/mês. Feito em dois níveis (decisão do fundador em 06/12, sem esperar PV-03): Início, Agenda, Quem chamar hoje? e Pacientes soltos; o resto em **Gestão financeira**, **Marketing e fidelidade** e **Cadastros**, recolhíveis. O grupo da página atual abre sozinho. Planos & Assinatura foi para o rodapé. **Revisitar com PV-04:** se ela nunca abre um grupo, a ordem ou o corte estão errados |
| `PV-06` | **Decisão de preço:** R$ 39 (pesquisa §4.3 do go-live) ou R$ 80 (código, `pricing.py:50`) | `[x]` | — | **Decidido em 06/12:** a página segue em R$ 80; R$ 39 é o cupom `FUNDADORA39` (FIXED R$ 41, só mensal, 20 usos, migration 0042), entregue a quem o fundador escolher. Vale em toda cobrança, porque vira o `value` da assinatura no Asaas. A R$ 80 o produto fica na faixa do Trinks/Avec com escopo mais estreito. 1 atendimento recuperado (R$ 107 de lucro) paga 2,7 meses a R$ 39 e 1,3 mês a R$ 80 |
| `PV-07` | Trial de 30 dias e "sem fidelidade" na página de planos | `[x]` | PV-06 | `billing_service.py:127` usa 14 dias; com ~10 atendimentos/mês ela não completa um ciclo de uso. Sem fidelidade é diferenciação de custo zero |
| `PV-08` | Design P0: modo escuro legível e cor de ação ≠ cor de sucesso | `[ ]` | — | Review de 06/12: 1.298 hex fixos quebram o modo escuro (valores invisíveis). Só o P0; troca de paleta espera o feedback da cliente |
| `PV-13` | Portfólio no link da bio: experiência, formação, região e avaliações do Google | `[x]` | — | **Exceção à regra do ciclo, decidida pelo fundador em 06/12.** Lastro: maioria das pacientes vem de Instagram/Google, "alguns pedem informações e não avançam" e ela tem 35 avaliações no Google ([`ENTREVISTA.md`](../produto/ENTREVISTA.md)). Na mesma página de agendamento, não numa nova: um link só. **Medir no PV-04:** quantas profissionais preenchem. Galeria antes/depois (fotos com consentimento de publicação) fica para depois da porta |
| `PV-GATE` | 🔴 **Porta:** receita atribuível do mês (reativação + no-show evitado) > preço do plano | `[ ]` | PV-03, 30–45 dias | **Se NÃO:** parar e entender (não usou? usou e não recuperou?). Não construir cadastro público nem cobrança. **Se SIM:** seguir para autoatendimento abaixo |

## Depois da porta (não começar antes)

| ID | Task | Nota |
|---|---|---|
| `PV-10` | Cadastro público + sandbox Asaas (`CR-32`/`CR-33`) + paywall (`CR-20`) | Porta da Fase 4: uma colega dela assina sozinha e paga sem ajuda |
| `PV-11` | Lembrete **automático** por WhatsApp (API oficial) | **Capacidade, não configuração:** custo por mensagem, template aprovado pela Meta, fila de envio. Só se `PV-01` provar que confirmação reduz no-show |
| `PV-12` | Sinal via Pix no agendamento público | **Capacidade:** cobrança em nome da profissional (subconta). Decidir o modelo antes de codar |

## Evidência

**PV-13 (07/12/2026):** migration 0043 (4 colunas opcionais em `professionals`). `tests/test_public_portfolio_integration.py` (7): os campos aparecem no `GET /public/agenda/{slug}` já sem espaços; campo ausente não apaga, `null`/vazio apaga; `reviews_url` recusa `javascript:`, `data:`, `http://` e `https://` sem domínio; ano futuro é recusado. No navegador, em 390px contra a API real: preenchi em "Personalizar", o `javascript:` foi barrado na tela, o Postgres gravou os 4 campos e a página pública mostrou "10 anos de experiência", a região, a lista de formação e o botão de avaliações.

**PV-06 e PV-07 (06/12/2026):** `test_clinica_nova_ganha_30_dias_de_teste` (falha com 14). `POST /billing/coupons/validate` na API real: `FUNDADORA39` no mensal devolve `final_amount "39.00"`; no trimestral é recusado. Os 18 textos "14 dias" do front leem `TRIAL_DAYS` (`features/billing/trial.ts`); `/planos` em 390px sem nenhum "14 dias". Clínicas criadas antes continuam com 14 dias (o `trial_ends_at` delas já está gravado).

**PV-02 (06/12/2026):** variável salva no Render pela profissional. `GET https://api.luminamanager.com/api/v1/public/confirmations/abc` responde 404 "Link de confirmação inválido ou expirado." Sem o segredo, a resposta seria 503.

**PV-05 (06/12/2026):** `Sidebar.test.tsx` cobre: grupos fechados por padrão, o grupo da página atual abrindo sozinho, abrir e fechar lembrado no aparelho. Conferido em 390px com emulação de toque: 7 linhas no menu, Estoque abre Cadastros com o item marcado, nenhum erro no console vindo do menu.

**PV-01 (06/12/2026):**
- `tests/test_presence_confirmation.py`: o token é assinado e verificado, rejeita adulteração, segredo trocado, produção sem segredo e token de outro tenant (404). O lembrete traz o link, a paciente confirma (idempotente, grava `PATIENT`), a profissional confirma (`PROFESSIONAL`) e sessão concluída devolve 409. Suíte completa: 533 testes passando. Os 2 erros de `test_supabase_auth_integration` já existiam antes do PV-01: credencial do usuário de teste inválida.
- Teste no navegador contra a API real, em 390px: abri o link gerado pelo `GET /sessions/unconfirmed`, cliquei em "Confirmo minha presença", a tela mostrou "Presença confirmada" e o Postgres registrou `status=SCHEDULED, confirmed_via=PATIENT, confirmed_at` preenchido.

## Bugs encontrados de passagem (já existiam, fora do escopo)

| ID | Bug | Nota |
|---|---|---|
| `PV-B1` | O cabeçalho `X-Warnings` leva texto com acento: `sessions.py:105` e `bookings.py:23,54` | Cabeçalho HTTP é latin-1. Um aviso de conflito de horário com "ç/ã" estoura `UnicodeDecodeError` no cliente de teste e pode quebrar proxies. Codificar (RFC 8187 ou ASCII) ou mover o aviso para o corpo |
| `PV-B3` | ~~`GET /supplies/movements/recent` dava 500 sempre~~ (corrigido em 06/12) | O repositório chamava `_scoped_for`, que não existe. Os testes de estoque eram só mock; agora há teste de integração com o caso cross-tenant |
| `PV-B4` | Cupom recusado por ciclo mostra "ciclos: MONTHLY" (nome interno em inglês) | `billing_service.validate_coupon` monta a mensagem com o valor do enum. Deveria dizer "Mensal". Baixo impacto: só aparece se ela tentar o cupom no trimestral/anual |
| `PV-B2` | `test_supabase_auth_integration` dá erro com `invalid_credentials` | A senha do usuário de teste no Supabase não bate com o `.env`. Não é regressão de código |
