# docs/ — Índice da documentação

Organização por **estado de execução**, não por assunto. A pergunta que esta pasta responde é: *o que já foi feito, o que está em andamento, e o que falta.*

**Última auditoria de estado:** 2026-09-06 (verificada contra o código e contra os gates, não contra os docs)

---

## Estrutura

| Pasta | Significado | Regra |
|---|---|---|
| [`finished/`](finished/) | Entregue e verificado | Só entra aqui com evidência: teste passando, ou verificação no código |
| [`in_progress/`](in_progress/) | Começado, com itens abertos | Sai daqui quando o último `[ ]` fechar |
| [`pending/`](pending/) | Não começado | Backlog de futuro |

Documentos **atemporais** (não têm estado de execução) ficam fora das pastas de estado:

| Onde | O quê |
|---|---|
| [`ENGENHARIA.md`](../ENGENHARIA.md) (raiz) | As sete invariantes e o porquê de cada uma |
| [`produto/`](produto/) | [`MVP_v6.md`](produto/MVP_v6.md) (escopo original), [`ENTREVISTA.md`](produto/ENTREVISTA.md) (dados da cliente zero), [`requisitos.md`](produto/requisitos.md) (anotações cruas) |
| [`guias/`](guias/) | Manual da usuária e apresentação da plataforma |
| [`FREE_TIER_SERVICES.md`](FREE_TIER_SERVICES.md) | Infraestrutura e cotas gratuitas |
| [`LGPD_CONTRATO_OPERADOR.md`](LGPD_CONTRATO_OPERADOR.md) | Contrato de operador (LGPD) |

---

## finished/

| Arquivo | Conteúdo | Estado |
|---|---|---|
| [`BACKLOG_BILLING_ASAAS.md`](finished/BACKLOG_BILLING_ASAAS.md) | Assinaturas, Gateway Asaas v3, Trial de 14 dias, Promoção de Inauguração (80/65/50) e Cupons de Desconto | 24/24 ✅ |
| [`BACKLOG_AUDITORIA_2026-09-05.md`](finished/BACKLOG_AUDITORIA_2026-09-05.md) | Auditoria pós-Fase 2: agenda pública incorporada, LGPD, concorrência, telemetria de valor, simulador de preço, onboarding tolerante (I7) e resumo semanal | 17/17 ✅ |
| [`BACKLOG_SPRINT3_backend.md`](finished/BACKLOG_SPRINT3_backend.md) | Split por procedimento (E6), Exportação CSV, Projeção de recebíveis, Antecipação (E7) | 16/16 ✅ |
| [`BACKLOG_SPRINT2_backend.md`](finished/BACKLOG_SPRINT2_backend.md) | ROI, Anti-No-Show, Importação em lote, Templates + 3 ações corretivas (AC-01, AC-02, AC-07) | 23/23 ✅ |
| [`BACKLOG_SPRINT2_frontend.md`](finished/BACKLOG_SPRINT2_frontend.md) | ROI, Anti-No-Show, Importação em lote, Templates, PWA + 4 ações corretivas | 27/27 ✅ |
| [`BACKLOG_V2_frontend.md`](finished/BACKLOG_V2_frontend.md) | CSS Modules, Error Boundaries, Templates de mensagem, Telemetria | 13/13 ✅ |
| [`QA_CONSOLIDADO.md`](finished/QA_CONSOLIDADO.md) | Relatório de QA das Sprints 1-3 | Histórico |
| [`QA_backend.md`](finished/QA_backend.md) | Auditoria de bugs — backend | Histórico |
| [`QA_frontend.md`](finished/QA_frontend.md) | Auditoria de bugs — frontend | Histórico |

> ⚠️ **Os três relatórios de QA estão defasados.** Auditoria de 2026-09-03 verificou os 5 bugs que eles listam como abertos — **todos já corrigidos no código**:
>
> | Bug | Estado real |
> |---|---|
> | `BUG-BACK-S2-02` telefone em bookings | ✅ `session_service.py` lê `b.patient.phone` |
> | `BUG-FRONT-S2-05` separador `;` no import | ✅ `line.split(/[\t,;]/)` |
> | `BUG-FRONT-S3-01` PWA `crypto` Node 18 | ✅ polyfill em `vite.config.ts` |
> | `BUG-FRONT-S2-03` prefixo `/api/v1` duplo | ✅ paths relativos via `client.ts` |
> | `BUG-FRONT-S2-02` fuso UTC no `NoShowAlert` | ✅ consome a API sem refiltrar |
>
> Mantidos como histórico. Consolidá-los é a task `V1-01` do backlog pendente.

---

## in_progress/

| Arquivo | Conteúdo | Escopo / estado |
|---|---|---|
| [`BACKLOG_PROVA_DE_VALOR.md`](in_progress/BACKLOG_PROVA_DE_VALOR.md) | Próximos passos de produto: provar valor com a cliente zero antes de investir em mais coisa | `PV-01` ✅ (paciente confirma presença), `PV-02` (segredo no Render), `PV-06` (preço) |
| [`BACKLOG_CODE_REVIEW_2026-12-06.md`](in_progress/BACKLOG_CODE_REVIEW_2026-12-06.md) | Code review completo: 28 itens entregues (segurança, financeiro, billing, testes) e 7 abertos/adiados | Ligar paywall, lucro realizado derivado, isolamento da suíte |
| [`HANDOFF_2026-12-10_backlog_ux.md`](in_progress/HANDOFF_2026-12-10_backlog_ux.md) | **Mais recente.** Estado após a base do backlog de UX (agenda, cobrança, caixa, despesas): o que ainda não foi clicado, decisões do dono e próximos passos | `V-01`..`V-05` (verificar em produção), `RW-00`, `RV-06b`, `RR-08` |
| [`HANDOFF_2026-12-06_pos_review.md`](in_progress/HANDOFF_2026-12-06_pos_review.md) | Estado atual, o que falta para cobrar de verdade (Asaas, paywall), decisões de produto e backlog de UX | `CR-32`/`CR-33` (sandbox e produção do Asaas), `UX-01` a `UX-07` |
| [`BACKLOG_REVISAO_2026-11-23.md`](in_progress/BACKLOG_REVISAO_2026-11-23.md) | Revisão de código: segurança da cobrança e da anamnese pública, CI, testes e UX | 14 de 20 ✅, 4 em andamento (REV-04, 09, 12, 20), 2 dependem de você (REV-14, REV-18) |

> As duas revisões foram feitas em paralelo, em branches diferentes, e unificadas na junção de 2026-12-06 (`sync/origin-main`). Itens podem se sobrepor: audite no código antes de confiar no status.

Próximo passo do go-live: Fase 3 do [`BACKLOG_GO_LIVE.md`](pending/BACKLOG_GO_LIVE.md); os itens P0 das revisões devem fechar antes de cobrar o primeiro cliente.

> Antes disso, `BACKLOG_SPRINT2_backend.md` moveu para `finished/` em 2026-09-04 após as 3 ações corretivas (AC-01, AC-02, AC-07) serem corrigidas e testadas.

---

## pending/

| Arquivo | Conteúdo | Escopo |
|---|---|---|
| [`BACKLOG_GO_LIVE.md`](pending/BACKLOG_GO_LIVE.md) | Go-live: 5 bloqueadores do primeiro login + 3 de segurança + pesquisa de concorrência e preço. Fases 0-2 ✅ concluídas | Do MVP pronto ao primeiro uso real |
| [`BACKLOG_VERSAO_COMPLETA.md`](pending/BACKLOG_VERSAO_COMPLETA.md) | Backlog da versão completa — 74 tasks em 8 épicos (V1 a V8) | Do go-live até SaaS em escala |
| [`BACKLOG_IA.md`](pending/BACKLOG_IA.md) | IA dentro do produto: rascunho de mensagem de retorno, resumo semanal narrado, alerta de prejuízo (AI-01 a AI-05) | A IA só lê números da API e escreve texto; nunca calcula dinheiro |
| [`BACKLOG_FILTROS_E_LAYOUT.md`](pending/BACKLOG_FILTROS_E_LAYOUT.md) | Filtros, sidebar, carrosséis, reengajamento (E1-E6) | ✅ Entregue — só `F6-05` aberto (decisão de escopo) |
| [`BACKLOG_PAGINACAO.md`](pending/BACKLOG_PAGINACAO.md) | Paginação compartilhada e tela de venda (PG-01..PG-12) | ✅ Entregue — PG-01..PG-12, conferido no Chrome com a API real |
| [`BACKLOG_ANALISE_UX_2026-12-10.md`](pending/BACKLOG_ANALISE_UX_2026-12-10.md) | Análise de UX externa: 19 bugs (`RB`), agenda (`RA`), venda e caixa (`RV`), WhatsApp automático (`RW`), ficha (`RC`), relacionamento (`RR`), navegação (`RN`), página pública (`RP`), diferenciais (`RD`), SaaS (`RS`) | Auditado no código em 2026-12-10; 3 fases com portões |
| [`BACKLOG_ROADMAP_2027.md`](pending/BACKLOG_ROADMAP_2027.md) | Roadmap em sprints a partir do mapa de melhorias de 2026-12-11: vitrine, cadastro público, sinal no Pix, WhatsApp oficial, Recepcionista IA, estética avançada. Reusa IDs de `RW`/`RD`/`RP`/`RS` e do go-live | 10 sprints (dez/2026 a abr/2027), 2 portões; auditado no código em 2026-12-11 |
| [`BACKLOG_WHATSAPP_PLANO_SUPERIOR.md`](pending/BACKLOG_WHATSAPP_PLANO_SUPERIOR.md) | WhatsApp oficial (Cloud API) como plano superior: lembrete, retorno, aniversário e campanha em massa; depois o primeiro agente de autoatendimento. Reempacota `WA`/`RW`/`IAR` do roadmap | **Adiado em 2026-12-17** em favor do assistente na web. Bloqueado por CNPJ (`LGL-01`); 2 portões; fatos da Meta verificados em 2026-12-17 |
| [`BACKLOG_ASSISTENTE_HIBRIDO.md`](in_progress/BACKLOG_ASSISTENTE_HIBRIDO.md) | Assistente na página pública: chat com botões, camada de IA (Groq) só no texto livre, ferramentas só de leitura, bateria de avaliação, modo sombra, saudação do WhatsApp Business apontando para o link | 3 fases e 2 portões; auditado no código e fatos da Groq verificados em 2026-12-17 |
| [`BACKLOG_FICHA_AVALIACAO.md`](in_progress/BACKLOG_FICHA_AVALIACAO.md) | Ficha de avaliação preenchida pela profissional na consulta (pele, plano de sessões, home care), editável e com histórico por paciente e data | Backend pronto (EV-01 a EV-03); telas EV-04 a EV-06 em andamento |

**As 4 lacunas do `BACKLOG_VERSAO_COMPLETA.md`** — reauditadas em 2026-09-04:

| # | Lacuna | Estado real (auditado no código) |
|---|---|---|
| L-1 | Não sabe cobrar | ✅ **Resolvida.** Módulo completo com Asaas v3, Trial 14d, Planos 80/65/50, RLS, Cupons e Webhooks |
| L-2 | Não tem cadastro público | ✅ **Confirmada.** Os 3 caminhos exigem privilégio preexistente |
| L-3 | Não tem produção | ⚠️ **Parcialmente desatualizada.** `backend/Dockerfile` e `railway.json` **existem**. Falta CI e infra do frontend |
| L-4 | Não se mede | ✅ **Confirmada, e pior:** o produto não mede o no-show evitado, que é seu maior alvo econômico |

> 🔴 **A auditoria de 2026-09-05 encontrou a maior entrega da semana sem documento algum:**
> a **agenda pública** (`/agendar/:slug`, migrations `0017`–`0021`, `api/v1/public_agenda.py`)
> é a `V8-04`, listada como fora de escopo no MVP spec e no último épico do
> `BACKLOG_VERSAO_COMPLETA.md`. Ela quebrou o gate `ruff` (8 erros, ✅ corrigidos) e coleta nome e telefone
> da paciente sem consentimento registrado. Tudo em
> [`BACKLOG_AUDITORIA_2026-09-05.md`](finished/BACKLOG_AUDITORIA_2026-09-05.md).

> 🔴 **A auditoria de 2026-09-04 encontrou 5 bloqueadores que nenhum documento registrava** —
> entre eles, a senha do setup ser coletada pela tela e descartada pelo backend
> (`system_service.py:29`). Estão todos em [`BACKLOG_GO_LIVE.md`](pending/BACKLOG_GO_LIVE.md).

---

## Onde fica o backlog vivo

O índice de coordenação de features entregues está em [`finished/BACKLOG.md`](finished/BACKLOG.md) — Super Admin, Multi-Tenant SaaS, Sprints 2 e 3, com links para esta pasta.

## Manutenção

- Ao fechar o último `[ ]` de um doc em `in_progress/`, mova para `finished/` com `git mv`.
- Ao começar um doc de `pending/`, mova para `in_progress/`.
- **Atualize o estado no momento da mudança, não em lote.** Este README existe porque a documentação anterior tinha divergido do código.
