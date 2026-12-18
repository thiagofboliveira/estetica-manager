# Backlog — WhatsApp oficial como plano superior e o primeiro agente de autoatendimento

> **Status: adiado (2026-12-17).** A primeira versão do agente vai para a página pública, com botões e IA só no texto livre: ver [BACKLOG_ASSISTENTE_HIBRIDO.md](../in_progress/BACKLOG_ASSISTENTE_HIBRIDO.md). Este plano continua válido para quando o canal for o WhatsApp oficial; o pré-requisito `LGL-01` (CNPJ) segue valendo para a empresa de qualquer forma.

**Origem:** pedido do Thiago em 2026-12-17: integração com a API da Meta como funcionalidade de um plano acima do Lumina Pro, com disparo em massa de promoções, lembrete de retorno e de aniversário. Depois, o primeiro agente de autoatendimento.
**Relação com outros backlogs:** detalha e reempacota as tasks `WA-*`, `RW-*` e `IAR-*` de [BACKLOG_ROADMAP_2027.md](BACKLOG_ROADMAP_2027.md). Onde a task já existe, o ID é reusado e o status vale lá. IDs novos deste doc: `DEC-03`, `LGL-*`, `PLN-*`, `WAM-*`, `MED-*`.
**Mudança de rumo em relação ao roadmap:** o roadmap punha o WhatsApp automático no plano base e a IA como adicional. Aqui o WhatsApp automático **sai do plano base** e vira o plano superior. Ver `DEC-03`.

---

## 1. Auditoria — o que já existe (2026-12-17)

| Peça | Estado | Evidência |
|---|---|---|
| Recursos ligados ou desligados por plano | **Existe**: catálogo no código, ligado/desligado no banco, tela no Super Admin | `domain/billing/plan_features.py`, `models/plan.py` (`plan_features`) |
| Consentimento de WhatsApp da paciente | **Existe** e é exigido no agendamento público | `models/patient.py:44` (`consent_whatsapp`) |
| Modelos de mensagem de campanha | **Existem** (texto livre, por categoria) | `models/campaign.py`, `services/campaign_service.py` |
| Disparo de campanha | **Manual**: link `wa.me`, uma paciente por vez | `features/whatsapp-campaigns/DispatchCampaignModal.tsx` |
| Fila de aniversários e de retorno | **Existem** ("Quem devo chamar hoje?") | `features/whatsapp-campaigns/useBirthdays.ts`, `models/return_opportunity.py` |
| Rascunho de mensagem com IA | **Parcial** (`AI-02`, `AI-06` em `[~]`) | [BACKLOG_IA.md](BACKLOG_IA.md) |
| Integração com a Cloud API da Meta | **Não existe** | `grep -rn graph.facebook backend/app` sem resultado |
| Mais de um plano com preço próprio | **Não existe**: a página de preços vende só o Lumina Pro | `domain/billing/pricing.py` (`get_all_plans` devolve 1 plano) |

**Consequência:** o produto já sabe **quem** chamar e **o que** dizer. Falta o canal que envia sozinho, e um segundo plano para cobrar por isso.

---

## 2. Fatos da Meta que mudam o desenho (verificados em 2026-12-17)

| Fato | Impacto no produto | Fonte |
|---|---|---|
| Promoção, oferta e retargeting são **template de marketing**. Template que mistura utilidade e marketing vira marketing | Retorno ("está na hora de retocar") e aniversário quase certamente caem em **marketing**. Só lembrete e confirmação de agendamento são **utilidade** | [SleekFlow](https://sleekflow.io/pt-br/blog/novo-modelo-cobran%C3%A7a-API-whatsapp), [SendPulse](https://sendpulse.com/br/knowledge-base/chatbot/whatsapp/changes-in-pricing-policy) |
| Brasil, desde 01/10/2026: marketing ≈ **R$ 0,32** por mensagem entregue; utilidade ≈ **R$ 0,035**; resposta dentro da janela de 24 h, grátis | Marketing custa ~9× utilidade. **O custo é dominado pela promoção em massa** | [useinvent](https://www.useinvent.com/pt-BR/whatsapp-pricing/brazil), [Meta — Pricing](https://developers.facebook.com/docs/whatsapp/pricing) |
| Desde 15/01/2026 a Meta proíbe **chatbot de IA de uso geral** na API; agente de atendimento, agendamento e suporte do próprio negócio continua permitido | O agente precisa ser **estreito**: catálogo, horários e agendamento da clínica. Nada de "assistente que responde qualquer coisa" | [respond.io](https://respond.io/blog/whatsapp-chatbot-policy-2026), [TechCrunch](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform/) |
| Para conectar números **de outras empresas**, o Lumina precisa virar **Tech Provider**: verificação do negócio na Meta + App Review com acesso avançado a `whatsapp_business_messaging` e `whatsapp_business_management` | **Pré-requisito sem código e que leva semanas.** A verificação no Brasil pede documento de empresa (cartão CNPJ, CCMEI ou contrato social) | [Meta — Become a Tech Provider](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers), [Wati — documentos por país](https://support.wati.io/pt-BR/articles/11463208-verificacao-de-negocios-da-meta-documentos-exigidos-por-pais) |
| **Embedded Signup com Coexistence:** a clínica conecta o número que já usa no app WhatsApp Business e **continua usando o app no celular** | Requisito de adoção: nenhuma esteticista troca de número nem larga o app. Coexistence é o fluxo padrão do onboarding | [Meta — Embedded Signup](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/overview/), [Meta — Partners](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview/) |

> ⚠️ Preço e regra da Meta mudam a cada trimestre. Revalidar antes de fixar o preço do plano (`DEC-03`) e de submeter templates (`WA-03`).

---

## 3. Custo estimado por clínica (estimado, I7)

Premissas: 1 promoção por mês para a base com consentimento, retornos e aniversários do mês, lembrete por atendimento.

| Clínica | Base com consentimento | Marketing/mês | Lembretes/mês | Custo Meta/mês (estimado) |
|---|---|---|---|---|
| Pequena (perfil da cliente zero, ~10 atendimentos/mês) | 120 | 145 msgs ≈ R$ 46,65 | 10 ≈ R$ 0,35 | **≈ R$ 47** |
| Média (2 promoções/mês) | 400 | 873 msgs ≈ R$ 280,84 | 60 ≈ R$ 2,10 | **≈ R$ 283** |

**Leitura:** o custo varia **6×** entre clínicas, e quase tudo vem de promoção. Um preço fixo com envio ilimitado quebra a margem na primeira clínica que disparar para a base inteira. Isso decide o `DEC-03`.

---

## 4. Decisões antes de codar

| ID | Decisão | Status | Recomendação | Nota |
|---|---|:--:|---|---|
| `DEC-03` | Empacotamento: WhatsApp automático no plano base ou num plano superior? E quem paga a Meta? | `[ ]` | **Plano superior ("Lumina Automático"). A clínica paga a Meta direto**, com o cartão dela no WhatsApp Manager. O Lumina cobra só o software | Pedido do Thiago. Com a Meta paga pela clínica, o Lumina não carrega risco de margem (§3) e não vira revendedor de mensagem. Custo: um passo a mais no onboarding (cadastrar o cartão na Meta). Alternativa, se a fricção matar a ativação: pacote de mensagens incluso + excedente cobrado. Decidir com 3 clínicas reais (`DSC-02` do roadmap) |
| `DEC-04` | Preço do plano superior | `[ ]` | Hipótese inicial: **R$ 80 a mais que o Pro** (R$ 160/mês no mensal) | Ancorar no lastro da entrevista: ~20% de faltas ≈ R$ 560/mês perdidos (estimado). Se o lembrete automático recuperar metade, paga o plano com folga. Validar o preço em entrevista antes de publicar |
| `DEC-02` | Regra de "nada sai sem revisão" do [BACKLOG_IA.md](BACKLOG_IA.md) §5 | `[ ]` | Já proposta no roadmap: utilidade sai sozinha; marketing sai sozinho **só a partir de modelo aprovado pela profissional**; texto gerado por IA continua com revisão até o Portão 2 | Fechar junto com o `DEC-03` |

---

## 5. Épicos e tasks

Status: `[ ]` TODO · `[~]` WIP · `[x]` DONE · `[!]` BLOCKED · `[-]` adiado

### LGL — Pré-requisitos sem código (começar já, levam semanas)

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `LGL-01` | Abrir CNPJ do Lumina (confirmar com contador se a atividade cabe no MEI ou exige ME) | `[!]` | — | **Bloqueia tudo deste doc.** A verificação do negócio na Meta pede documento de empresa, e Tech Provider exige negócio verificado. Também resolve a nota fiscal da assinatura |
| `WA-01` | Verificar o negócio Lumina no Meta Business Manager | `[ ]` | LGL-01 | Já existe no roadmap. O site precisa mostrar a razão social e o CNPJ no rodapé, motivo comum de recusa |
| `LGL-02` | Criar o app na Meta e concluir o fluxo de Tech Provider: App Review com acesso avançado a `whatsapp_business_messaging` e `whatsapp_business_management`, mais Access Verification | `[ ]` | WA-01 | O App Review pede um vídeo do fluxo. Gravar com uma clínica de teste e o número de teste da Meta |
| `LGL-03` | Política de privacidade e termos: Meta como suboperadora, finalidade de marketing, opt-out | `[ ]` | — | Atualizar o [LGPD_CONTRATO_OPERADOR.md](../LGPD_CONTRATO_OPERADOR.md). A Meta pede a URL da política no App Review |

### PLN — Plano superior

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `PLN-01` | Nova chave de recurso `whatsapp_auto` no catálogo `plan_features` e menu/rotas que a respeitam | `[ ]` | — | A infraestrutura já existe (Estoque e Clube VIP usam). Regra atual: o que o banco não diz conta como **ligado**. Para recurso **pago**, o padrão tem que ser **desligado**, senão o Pro ganha o recurso de graça. Teste que prove |
| `PLN-02` | Segundo plano com preço próprio em `pricing.py` e na página de planos; troca de plano no checkout do Asaas | `[ ]` | DEC-04 | Fecha também o item "Essencial e Pro sem preço" da revisão de 17/12. Plano e cobrança passam a andar juntos: trocar o plano no Super Admin sem mudar a cobrança é como hoje se paga um plano e se usa outro |
| `PLN-03` | Upgrade e downgrade: diferença proporcional, e o que acontece com campanhas agendadas ao rebaixar | `[ ]` | PLN-02 | Ao rebaixar, o agendamento pausa e não apaga. A clínica não pode perder campanhas montadas |

### WA — Canal oficial (base técnica)

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `WA-02` | Embedded Signup **com Coexistence**: a clínica conecta o número do app WhatsApp Business; guardar o token por tenant, cifrado | `[ ]` | LGL-02, PLN-01 | Já existe no roadmap. Adendo: Coexistence é o padrão, não a exceção. A tela de conexão explica o passo do cartão na Meta (`DEC-03`) |
| `WA-03` | Templates: utilidade (lembrete, confirmação) e marketing (retorno, aniversário, promoção), com versão e estado de aprovação | `[ ]` | WA-02 | Já existe no roadmap. Adendo: o modelo de campanha (`CampaignTemplate`) vira template da Meta com variáveis (`{{1}}` = primeiro nome). A aprovação leva horas ou dias; a tela mostra "em análise", "aprovado" e "recusado" |
| `WA-04` | Fila de envio com retry, idempotência por mensagem e status (enviado, entregue, lido, falhou) via webhook | `[ ]` | WA-02 | Já existe no roadmap. Webhook com assinatura verificada (DoD de cobrança vale aqui também) |
| `WA-06` | Opt-out e consentimento: só envia com `consent_whatsapp`; "SAIR" ou "PARAR" desliga marketing da paciente | `[ ]` | WA-04 | Já existe no roadmap. **Marketing nunca sai para quem não consentiu**, nem se a profissional pedir. Teste que prove |
| `WA-07` | Custo estimado **antes** de enviar ("~R$ 38 para 120 pacientes") e gasto do mês por clínica | `[ ]` | WA-04 | Já existe no roadmap. Com a Meta paga pela clínica, isso é transparência, não teto de margem. Rotular como estimado (I7) |
| `WA-12` | Mensagens enviadas pelo app no celular (Coexistence) aparecem na linha do tempo da paciente | `[ ]` | WA-02 | Sem isso, o Lumina e o celular contam histórias diferentes. Confirmar na documentação o webhook de eco do app antes de estimar |

### WAM — O que o plano superior vende

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RW-01` | Lembrete automático na véspera e 2 h antes, com Confirmar e Remarcar | `[ ]` | WA-03, RW-02 | Já existe no roadmap. **Primeiro a entregar**: utilidade, barato (R$ 0,035) e ataca as ~20% de faltas, o maior lastro da entrevista |
| `WAM-01` | Retorno automático: a oportunidade em "Quem devo chamar hoje?" vira envio agendado com o template de retorno; a profissional liga e desliga por procedimento | `[ ]` | WA-03, WA-06 | Hoje é 1 clique por paciente. Oportunidade continua nascendo só em `COMPLETED`/`NO_SHOW` (I6). Venda em até 21 dias continua atribuída no ROI, agora por envio automático |
| `WAM-02` | Aniversário automático: envio às 9 h no fuso da clínica (I4), com cupom opcional do Clube VIP | `[ ]` | WA-03, WA-06 | Fila já existe (`useBirthdays`). Template de marketing. Cupom só se o Clube VIP estiver ligado no plano |
| `WAM-03` | Campanha em massa: escolher modelo aprovado + público (todas com consentimento, por procedimento, inativas há X dias, nível VIP) + data; ver custo estimado; confirmar | `[ ]` | WA-07, WAM-04 | O pedido central. A confirmação mostra **quantas pessoas, quanto custa e quando sai**: envio em massa é irreversível |
| `WAM-04` | Proteções de envio: limite de frequência por paciente (ex.: no máximo 1 marketing a cada 7 dias), janela de horário (8 h–20 h), envio em lotes respeitando o limite de mensagens do número | `[ ]` | WA-04 | Protege o número da clínica. Bloqueio por denúncia é o pior cenário: ela perde o canal principal de agenda |
| `WAM-05` | Resultado de cada campanha: enviados, entregues, lidos, respostas, agendamentos em 21 dias e receita atribuída (estimada) | `[ ]` | WAM-03, WA-04 | Reaproveita a atribuição do ROI. É o número que justifica o plano superior na renovação |

### MED — Medir antes de seguir

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RW-05` | Taxa de faltas antes e depois do lembrete automático | `[ ]` | RW-01 | Já existe no roadmap |
| `MED-01` | Por plano: % de clínicas no superior, gasto médio na Meta, receita atribuída a campanhas | `[ ]` | WAM-05 | "Um sistema que não se mede não pode ser melhorado." Entra nas Métricas do Super Admin |

**Portão A (depois de `RW-01` + `WAM-01..05` em 3 clínicas):** alguma clínica paga o plano superior e o envio automático gera agendamento atribuído.
- **Sim** → abrir o plano superior para todas e começar o agente (`IAR`).
- **Não por preço** → testar pacote incluso (alternativa do `DEC-03`) antes de mexer no agente.
- **Não por efeito** (envio não gera agendamento) → revisar modelos e frequência; o agente espera.

---

## 6. Agente de autoatendimento — primeira versão

Detalha `IAR-01..06` do roadmap. **Só começa depois do Portão A.**

### Escopo da v1 ("recepcionista", não "assistente")

| Faz | Não faz (vai para a humana) |
|---|---|
| Responde preço, duração, preparo e cuidados **do catálogo da clínica** | Qualquer dúvida clínica: contraindicação, reação, "isso é normal?" |
| Mostra horários livres reais e **agenda** pelo mesmo serviço do link público | Negociar preço ou desconto fora do que a profissional cadastrou |
| Remarca ou cancela pela política de cancelamento cadastrada | Reclamação, cobrança, intercorrência |
| Envia endereço, mapa e link de anamnese | Assuntos fora da clínica: recusa educadamente (exigência da Meta, §2) |

### Tasks

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `IAR-01` | Agente com ferramentas fixas: `catalogo`, `horarios_livres`, `agendar`, `remarcar`, `politica`, `endereco`. Cada ferramenta chama um serviço existente | `[ ]` | RW-02, AI-01, Portão A | Já existe no roadmap. Adendo: **sem ferramenta de texto livre sobre o banco** (regra do AI-07). `agendar` usa o `booking_service`, com as mesmas validações do link público |
| `IAR-02` | Passagem para a humana: dúvida clínica, reclamação, pedido explícito, baixa confiança ou 2 tentativas sem resolver. Avisa a profissional e **para de responder naquela conversa** | `[ ]` | IAR-01 | Já existe no roadmap. Com Coexistence, quando a profissional responde pelo celular o agente pausa sozinho naquela conversa (depende de `WA-12`) |
| `IAR-04` | Contexto enviado ao modelo **sem** CPF, anamnese, fotos ou histórico clínico; teste que prova | `[ ]` | IAR-01 | Já existe no roadmap |
| `IAR-07` | Modo sombra: por 1 semana o agente só **sugere** a resposta para a profissional aprovar, antes de responder sozinho | `[ ]` | IAR-01 | Mede a qualidade sem risco e dá confiança à cliente. Liga e desliga por clínica |
| `IAR-08` | Responde só dentro da janela de 24 h aberta pela paciente (grátis), nunca inicia conversa | `[ ]` | IAR-01 | Mantém o custo de Meta do agente perto de zero e fora da regra de marketing |
| `IAR-05` | Empacotamento do agente: incluso no plano superior com teto de conversas, ou adicional | `[ ]` | IAR-06 | Já existe no roadmap. Decidir com os dados do `IAR-06`, não antes |
| `IAR-06` | Medir: % resolvidas sem humana, % de agendamentos feitos pelo agente, passagens por motivo, custo de IA por conversa | `[ ]` | IAR-01 | Já existe no roadmap. Critério do Portão 2 |

**Portão 2** (do roadmap, mantido): o agente resolve a maioria das conversas no beta, sem incidente clínico. Se não, volta ao modo sombra.

---

## 7. Riscos

| Risco | Efeito | Mitigação |
|---|---|---|
| Lumina sem CNPJ | Nada deste doc sai do papel | `LGL-01` primeiro. É o caminho crítico |
| Template de retorno ou aniversário recusado como utilidade, ou bloqueado | Envio automático para; custo maior que o previsto | Submeter já como marketing; ter texto alternativo aprovado |
| Denúncias de spam derrubam a qualidade do número da clínica | A clínica perde o canal de agenda | `WAM-04` (frequência e horário), opt-out em 1 palavra, consentimento obrigatório |
| Esteticista não consegue cadastrar o cartão na Meta | Plano vendido e não ativado | Tela guiada no `WA-02`; medir a ativação; alternativa de pacote incluso no `DEC-03` |
| Agente responde dúvida clínica | Risco de saúde e de reputação | Lista de recusa no `IAR-02`, modo sombra (`IAR-07`), Portão 2 |
| Meta muda preço ou regra | Margem e escopo mudam | Revalidar §2 a cada trimestre; com a clínica pagando a Meta, o Lumina não absorve o aumento |

---

## 8. Ordem sugerida

1. **Agora (sem código):** `LGL-01` → `WA-01` → `LGL-02`, `LGL-03`. Em paralelo: `DEC-03`/`DEC-04` com 3 entrevistas (`DSC-02`).
2. **Enquanto a Meta analisa:** `PLN-01..03` (o plano superior existe e pode ser vendido com "em breve" só depois que o App Review passar).
3. **Com o Tech Provider aprovado:** `WA-02..07` → `RW-01` (lembrete, primeiro) → `WAM-01`, `WAM-02` → `WAM-03..05`.
4. **Portão A.**
5. **Agente:** `IAR-01`, `IAR-02`, `IAR-04`, `IAR-08` → `IAR-07` (sombra) → `IAR-06` → Portão 2 → `IAR-05`.
