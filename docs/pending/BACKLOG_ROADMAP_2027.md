# Backlog — Roadmap 2027: do link de 1 clique ao sistema que age sozinho

**Origem:** artefato "Lumina Manager — Mapa de melhorias e roadmap" (2026-12-11), revisado contra o código no mesmo dia.
**Ritmo assumido:** sprints de 2 semanas, 1 dev. Sprint 1 começa em 2026-12-14.
**Relação com outros backlogs:** este doc **ordena em sprints** tasks que já existem em [BACKLOG_ANALISE_UX_2026-12-10.md](BACKLOG_ANALISE_UX_2026-12-10.md) (`RW`, `RD`, `RP`, `RS`) e [BACKLOG_GO_LIVE.md](BACKLOG_GO_LIVE.md) (`B`, `G`, `S`). Onde a task já existe, o ID original é reusado e o status vale lá; IDs novos (`FX`, `WA`, `PIX`, `IAR`, `CLN`, `CRS`, `DEC`, `DSC`) só decompõem ou acrescentam.
**Atualização 2026-12-17:** o WhatsApp automático e a Recepcionista IA foram reempacotados num plano superior em [BACKLOG_WHATSAPP_PLANO_SUPERIOR.md](BACKLOG_WHATSAPP_PLANO_SUPERIOR.md) (`DEC-03`), que depois foi **adiado**: a primeira versão do agente é o assistente na página pública, em [BACKLOG_ASSISTENTE_HIBRIDO.md](../in_progress/BACKLOG_ASSISTENTE_HIBRIDO.md). As tasks `WA`/`RW`/`IAR` continuam valendo aqui para quando o canal for o WhatsApp oficial.
**Regra de ordem:** primeiro o que destrava receita (cliente consegue entrar, agendar e pagar); depois o que reduz perda (falta); por último o que diferencia (IA, clínico).

---

## 1. Auditoria — o que o artefato assumiu e o que o código mostra

| Afirmação do artefato | Estado real | Evidência |
|---|---|---|
| Agendamento pelo link não cria a ficha | **Cria** — busca por telefone normalizado ou cria `Patient` | `services/booking_service.py:70-102` |
| Link público com "0 serviços" | Lista só procedimentos `is_active` + `type == SERVICE`. Provável dado, não bug | `api/v1/public_agenda.py:231-240` |
| Registrar acessos do "visualizar como" | **Já existe**, append-only | `models/impersonation_audit.py` |
| API em plano do Render que hiberna | Deploy é **Railway**, com healthcheck | `backend/railway.json` |
| Resumo semanal na fase Agora | **Já existe** (V5-01/V5-02), opt-in e descadastro. Falta envio automático | `api/v1/weekly_summary.py` |
| Lembrete e confirmação | Existe como link `wa.me` + confirmação assinada (PV-01). **Não é automático** | `domain/messaging/templates.py:71-81`, `core/config.py:108` |
| Indicação rastreável | **Já existe**: `referral_code`, `referred_by_id`, pontos creditados na venda | `models/patient.py:62-65`, `services/sale_service.py:369` |
| Lote ligado ao mapa de aplicação | `lot_number` existe no frasco; **sessão não aponta para frasco** | `models/vial.py:54` |
| Termos e anamnese por procedimento | Anamnese é **um modelo ativo por profissional**, não por procedimento | `BACKLOG_ANAMNESE_E_GESTAO_CLINICA.md` (AN-04) |
| WhatsApp automático | **Não existe** integração com a Cloud API; todo envio é clique da profissional | `grep graph.facebook` sem resultado |
| Marca "Estética Manager" na aba | Confirmado | `frontend/index.html:11` |
| Meta padrão de R$ 30.000 | Confirmado como atalho | `FinancialSettingsForm.tsx:347`, `OnboardingChecklist.tsx:367` |
| Cadastro público | **Não existe** (`B-02`/`B-02a` abertos) | `pending/BACKLOG_GO_LIVE.md:180-181` |

**Consequência para a priorização:** quatro dos seis "ganhos rápidos" do artefato (lembrete, pós-procedimento, resumo, lista de espera) dependem da WhatsApp Cloud API, que é um épico próprio. Sem ela, viram mais um link de 1 clique.

---

## 2. Visão por sprint

| Sprint | Datas | Tema | Ganho esperado | Porta ao final |
|---|---|---|---|---|
| S0 | 14/12 – 20/12 | Corrigir a vitrine e começar o que tem prazo longo | Link público funcionando; verificação na Meta iniciada | — |
| S1 | 21/12 – 03/01 | Porta de entrada | Clínica nova entra sem SQL manual | — |
| S2 | 04/01 – 17/01 | Sinal no Pix ao agendar | Falta passa a custar à cliente, não à profissional | — |
| S3 | 18/01 – 31/01 | WhatsApp oficial (base) | Envio sem clique, com template aprovado | — |
| S4 | 01/02 – 14/02 | Lembrete, pós-procedimento e resumo automáticos | Fim do "1 clique" nos envios transacionais | **Portão 1** |
| S5 | 15/02 – 28/02 | Encher a agenda | Horário cancelado volta a ser vendido | — |
| S6–S7 | 01/03 – 28/03 | Recepcionista IA (beta, 3 clínicas) | Agendamento sem a profissional digitar | **Portão 2** |
| S8–S9 | 29/03 – 25/04 | Estética avançada | Rastreabilidade e prontuário que salão não tem | — |
| Depois | mai/2027+ | Recorrência e rede | Receita previsível | Reavaliar com dados |

**Lastro do ganho (ENTREVISTA.md):** a cliente zero tem ~20% de faltas sem aviso e ticket de R$ 280 na acne. Com ~10 atendimentos/mês, isso é **≈ R$ 560/mês perdidos (estimado)**, mais que o lucro líquido dela (R$ 800). É por isso que sinal e lembrete vêm antes de IA.

---

## 3. Sprints e tasks

Status: `[ ]` TODO · `[~]` WIP · `[x]` DONE · `[!]` BLOCKED · `[-]` adiado

### S0 — Corrigir a vitrine (1 semana)

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `FX-01` | Reproduzir "0 serviços" no link público da Fabiana em aba anônima e conferir os procedimentos dela no banco de produção (`is_active`, `type`, `professional_id`) | `[ ]` | — | Se for real, **nenhuma cliente consegue agendar pelo link**. O código filtra certo; a suspeita é dado (procedimento como `PRODUCT`, inativo ou em outro tenant). Corrigir o dado e, se a causa for UX do cadastro, abrir task de prevenção |
| `FX-02` | Reproduzir "Pacientes vazia" com agendamento existente | `[ ]` | — | O código cria a ficha quando há nome e telefone. Verificar se o agendamento foi manual sem telefone ou se é efeito do "visualizar como". Fechar como "não reproduz" se for o caso |
| `FX-03` | Tirar a conta de Super Admin da equipe da clínica | `[ ]` | — | Hoje o Thiago aparece como profissional da Fabiana. Suporte não pode ser membro do tenant: distorce relatório por profissional e expõe anamnese e fotos (dado sensível, LGPD). O log de quem/quando já existe |
| `RS-02` | "Entrar como": registrar também **o que** foi alterado | `[ ]` | — | Task existente (UX). Completa o FX-03 pela LGPD |
| `FX-04` | Marca da plataforma (Lumina): `<title>`, favicon, `og:title`, `og:description`, `og:image` no `index.html` e na página pública | `[ ]` | — | A prévia do link no WhatsApp é a primeira impressão da cliente final. Meia hora de trabalho. Nome e logo **da clínica** na página pública é o `RP-01` |
| `FX-05` | Meta inicial sugerida a partir do ponto de equilíbrio (ou do histórico, quando houver) no lugar do atalho de R$ 30.000 | `[ ]` | — | 1% de meta atingida desanima quem começa. Sugestão marcada como estimada (I7) |
| `FX-06` | Medir o tempo da primeira requisição do dia na API e na página pública (Railway) | `[ ]` | — | O artefato viu "Carregando..." por segundos. Medir antes de mudar plano; se passar de 2 s, abrir task de cache/pré-aquecimento |
| `RW-00` | Decisão: API oficial da Meta ou integração não oficial | `[ ]` | — | Task existente (UX). **Recomendação: oficial** — a não oficial arrisca banimento do número da clínica, o pior cenário para a cliente |
| `WA-01` | Iniciar verificação do negócio na Meta (Business Manager) e escolher o provedor da Cloud API (direto na Meta ou BSP) | `[ ]` | RW-00 | **Não é código e leva semanas.** Começar agora para não travar S3. Decidir também quem paga a conversa (plataforma ou clínica) |
| `DSC-01` | Começar a medir 30 dias da agenda da Fabiana: faltas, mensagens por dia, tempo respondendo WhatsApp | `[ ]` | — | Vira o baseline do Portão 1 e o primeiro estudo de caso. A taxa de falta já é medida no produto (`G-11`); falta o tempo no WhatsApp |
| `DSC-02` | Agendar 5 entrevistas com esteticistas da lista de prospecção | `[ ]` | — | Perguntas: como agendam, faltas/mês, tempo no WhatsApp, quanto pagariam por recepcionista IA. **Resultado decide S6** |

### S1 — Porta de entrada

Reaproveita tasks já existentes em [BACKLOG_GO_LIVE.md](BACKLOG_GO_LIVE.md); não duplicar IDs.

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `B-02` | `POST /signup` — cadastro público numa transação | `[~]` | — | **Código pronto e testado no Postgres; falta o convite com o Supabase real.** `POST /api/v1/public/signup` (`app/api/v1/signup.py`, `services/signup_service.py`): numa transação cria `clinic` + `user` admin + `professional` e grava o aceite dos termos (G-10) com IP. `financial_settings` e a assinatura TRIALING nascem sob demanda (`get_or_create_default`, `get_or_create_subscription` conta os 30 dias de `clinic.created_at`): **teste sem cartão**. Sem senha (convite do Supabase, como B-01). **Idempotente:** lock por e-mail (`pg_advisory_xact_lock`) — sem ele, o duplo clique recebia o mesmo id do Supabase (HTTP 422 recupera o id) e o desfazer apagava a conta recém-criada; o teste de 3 envios simultâneos falha sem o lock. Mesma resposta 202 para e-mail novo e existente (não enumera). 10 testes em `test_public_signup.py`. Falta: 1 cadastro real em produção com `SUPABASE_SERVICE_ROLE_KEY` (o convite chegar e a senha ser criada) |
| `B-02a` | Tela de cadastro público | `[~]` | B-02 | **Tela `/cadastro` clicada contra a API real e o Postgres (2026-12-18), com Supabase falso.** Nome, clínica, e-mail, WhatsApp e aceite. CTAs da landing e o `/planos` de quem não está logado levam para ela (o `/planos` deixou de pedir CPF e forma de pagamento antes do teste); o login ganhou "Teste grátis por 30 dias". Mesma pendência do B-02 |
| `S-04` | Rate limit em `/signup` e `/login` | `[~]` | B-02 | `/system/setup` já tem. Superfície pública nova sem limite é convite a abuso |
| `G-16` | SMTP próprio no Supabase | `[ ]` | — | Já deu 429 em testes. Convite e recuperação de senha falham em silêncio num pico de cadastros |
| `G-14` | Medir signup → primeiro lucro na tela | `[ ]` | B-02 | Meta < 10 min. Sem isso não se sabe se o onboarding perde clínicas |
| `FX-07` | Checklist de ativação: link público com ao menos 1 serviço ativo antes de divulgar | `[ ]` | FX-01 | Evita que a próxima clínica repita o "0 serviços". Aviso no onboarding e no painel |

### S2 — Sinal no Pix ao agendar

Decompõe o `RW-03` do backlog de UX.

**Decisão antes de codar (capacidade, não configuração):** o Asaas hoje cobra a **assinatura do SaaS** na conta da plataforma. Cobrar a paciente exige receber na conta **da profissional** (subconta Asaas ou chave própria). E o dinheiro do sinal tem que viver na `Sale` (I5), nunca no `Booking`.

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `DEC-01` | Decidir modelo de recebimento: subconta Asaas por profissional vs. chave da profissional vs. Pix estático com confirmação manual | `[ ]` | — | Define custo, onboarding e risco regulatório. Registrar a decisão neste doc |
| `PIX-01` | Regra de sinal por procedimento: exige sinal (sim/não) e valor ou percentual | `[ ]` | DEC-01 | Configuração (campo no procedimento). Ex.: injetável exige, limpeza não. `NUMERIC(12,2)`, string no JSON (I1) |
| `PIX-02` | Política de falta e cancelamento por clínica, exibida e aceita no agendamento público | `[ ]` | — | Sem aceite registrado, reter o sinal vira conflito. Guardar texto aceito + data (como `terms_acceptance`) |
| `PIX-03` | Cobrança Pix no fluxo público: reserva o horário por N minutos até o pagamento | `[ ]` | PIX-01, DEC-01 | Horário não pago volta a ficar livre. Sem isso o sinal bloqueia a agenda |
| `PIX-04` | Webhook do pagamento: confirma agendamento e registra o sinal como pagamento antecipado na `Sale` | `[ ]` | PIX-03 | Idempotente e com assinatura verificada (DoD de cobrança). Dinheiro na `Sale` (I5) |
| `PIX-05` | Falta com sinal: sinal retido vira receita; cancelamento no prazo vira crédito ou estorno conforme a política | `[ ]` | PIX-04 | Fecha o ciclo financeiro; aparece no lucro real e no ROI ("falta evitada / sinal retido") |
| `PIX-06` | Medir: taxa de falta com e sem sinal, por clínica | `[ ]` | PIX-04 | É o número que vende o produto e alimenta o Portão 1. Mesma medição do `RW-05`, recortada por sinal |

### S3 — WhatsApp oficial (base)

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `WA-02` | Conectar o número da clínica à Cloud API (embedded signup) e guardar o token por tenant, cifrado | `[ ]` | WA-01 | Cada clínica envia do próprio número. Biblioteca não oficial arrisca banimento do número da cliente |
| `WA-03` | Submeter e versionar templates transacionais: lembrete, confirmação, pós-procedimento, resumo semanal | `[ ]` | WA-02 | Fora da janela de 24 h só template aprovado sai. Aprovação leva dias |
| `WA-04` | Fila de envio com retry, idempotência por mensagem e registro de status (enviado, entregue, lido, falhou) | `[ ]` | WA-02 | Sem fila, falha da Meta vira lembrete perdido sem ninguém saber |
| `RW-02` | Webhook de entrada: respostas e botões (confirmar, remarcar) ligados ao agendamento | `[ ]` | WA-04 | Reaproveita a confirmação assinada do PV-01 |
| `WA-06` | Opt-out e consentimento: respeitar `consent_whatsapp`, "SAIR" desliga envios | `[ ]` | WA-04 | LGPD e política da Meta. Já existe consentimento no agendamento público |
| `WA-07` | Custo por conversa visível ao admin e teto por plano | `[ ]` | WA-04 | Conversa tem custo; sem teto a margem do plano de R$ 50 some |
| `DEC-02` | Atualizar a regra do [BACKLOG_IA.md](BACKLOG_IA.md) §5 ("sem envio automático sem revisão") | `[ ]` | — | Proposta: transacional (lembrete, pós) sai sozinho; marketing e texto de IA seguem com revisão até o Portão 2 |

### S4 — Envios automáticos

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RW-01` | Lembrete automático na véspera e 2 h antes, com Confirmar e Remarcar | `[ ]` | WA-03, RW-02 | Troca o clique atual por envio agendado. Horário no fuso da clínica (I4) |
| `WA-09` | Remarcação na conversa: "não posso" oferece 3 horários livres reais | `[ ]` | RW-01 | Recupera o horário em vez de perdê-lo. Reaproveita `get_free_slots` |
| `WA-10` | Pós-procedimento: orientações no dia e check-in em 24–48 h; resposta de problema avisa a profissional | `[ ]` | WA-03 | Orientação por procedimento (campo de texto). Diferencial clínico barato |
| `WA-11` | Resumo semanal enviado sozinho para a dona (o conteúdo já existe) | `[ ]` | WA-03 | Só troca o canal; respeita o opt-in do V5-02 |
| `RW-05` | Medir a taxa de faltas antes e depois dos lembretes; ligar ao ROI | `[ ]` | RW-01 | Alimenta a métrica norte (receita recuperada por clínica/mês) |

**Portão 1 (fim de S4, ~14/02/2027):** 10 clínicas pagantes **e** taxa de falta medida antes e depois de sinal + lembrete.
- **Sim** → S6 (Recepcionista IA).
- **Não por aquisição** (< 10 clínicas) → trocar S6–S7 por aquisição (`CRS-*`), IA espera.
- **Não por efeito** (falta não caiu) → investigar com `DSC-01` antes de investir em IA.

### S5 — Encher a agenda

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RW-04` | Lista de espera por dia/período; cancelou → avisa por ordem de chegada | `[ ]` | WA-04 | Capacidade (tabela nova). Horário cancelado hoje é receita perdida |
| `RD-01` | Agenda que se enche sozinha: horários vazios dos próximos 3 dias × clientes na janela de retorno | `[ ]` | RR-07, RW-01 | Une "Quem chamar hoje" à agenda. Marketing: segue com revisão (DEC-02) |
| `CRS-01` | Avaliação pós-atendimento: nota alta leva ao Google da clínica, nota baixa vai só para a profissional | `[ ]` | WA-03 | Aquisição barata para a clínica. Exibir as avaliações na página pública é o `RP-02` |

### S6–S7 — Recepcionista IA (beta com 3 clínicas)

Decompõe o `RD-02` do backlog de UX.

Só começa se o Portão 1 passar e `DSC-02` confirmar disposição a pagar.

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `IAR-01` | Agente com ferramentas fixas: preço, preparo e duração do catálogo; horários livres reais; criar agendamento pelo mesmo serviço do link público | `[ ]` | RW-02, AI-01 | Nunca SQL livre (regra do AI-07). Reaproveitar `booking_service` garante as mesmas validações |
| `IAR-02` | Passagem para a humana: dúvida clínica, reclamação ou baixa confiança | `[ ]` | IAR-01 | Erro em estética avançada é risco de saúde. Handoff é requisito, não extra |
| `IAR-03` | Cobrança de sinal pela conversa | `[ ]` | IAR-01, PIX-03 | Fecha o agendamento sem a profissional |
| `IAR-04` | Payload ao provedor sem CPF, anamnese ou fotos; teste que prova | `[ ]` | IAR-01 | DoD do BACKLOG_IA |
| `IAR-05` | Teto de conversas por plano e cobrança do adicional por faixa | `[ ]` | IAR-01, WA-07 | Empacotamento do artefato: WhatsApp e sinal no plano base, IA como adicional |
| `IAR-06` | Medir % de conversas resolvidas sem humana e % de agendamentos sem a profissional | `[ ]` | IAR-01 | Critério do Portão 2 |

**Portão 2 (fim de S7, ~28/03/2027):** IA resolve a maioria das conversas no beta, sem incidente clínico.
- **Sim** → abrir para todas como adicional pago.
- **Não** → manter só o transacional automático; IA volta a rascunho com revisão.

### S8–S9 — Estética avançada

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `CLN-01` | Ligar sessão ao frasco usado (`vial_id`) e à quantidade aplicada | `[ ]` | — | Capacidade: hoje o lote está só no frasco. Sem isso não há rastreabilidade em intercorrência |
| `CLN-02` | Mapa de aplicação por zona (pontos no rosto/corpo com unidades ou ml) | `[ ]` | CLN-01 | O que a Zenoti tem e nenhum sistema brasileiro faz bem. Reativa parte do `RD-07` (adiado) |
| `CLN-03` | Termos e anamnese por procedimento; resposta de risco gera alerta ao agendar | `[ ]` | — | Capacidade: hoje há um modelo ativo por profissional |
| `CLN-04` | Fotos padronizadas: guia sobre a foto anterior e comparação lado a lado | `[ ]` | — | `patient_photo` já tem `procedure_id`; falta a experiência de captura e comparação |
| `CLN-05` | Consentimento de uso de imagem antes de exportar antes/depois | `[ ]` | CLN-04 | LGPD. Sem consentimento registrado, a exportação fica bloqueada |
| `RD-03` | Plano de tratamento: N sessões, orçamento compartilhável cujo aceite cria o pacote, próxima data sugerida alimentando "Quem chamar hoje" | `[ ]` | PIX-04 | Oportunidade de retorno continua nascendo só em COMPLETED/NO_SHOW (I6); o plano só sugere a data |

---

## 4. Depois (sem sprint, reavaliar com dados)

| ID | Item | Por que espera |
|---|---|---|
| `CRS-02` | Clube de assinatura com Pix Automático (Asaas) | Depende de DEC-01 e de clínicas com recorrência; a cliente zero vende pacote, não assinatura |
| `CRS-03` | Portal da cliente (PWA) | Esforço alto; o WhatsApp automático cobre a maior parte do valor antes |
| `CRS-04` | NFS-e integrada (padrão nacional) | Confirmar com contador (`DSC-03`) quem do público-alvo emite e quando |
| `CRS-05` | Repasse para profissional-parceira (Lei 13.352/2016) | A cliente zero paga aluguel fixo, sem split; precisa de clínica com parceiras para validar |
| `CRS-06` | Página pública com SEO local e agenda no Google | Útil depois de a vitrine estar estável e com avaliações |
| `CRS-07` | Benchmark anonimizado entre clínicas | Só faz sentido com base de clientes |
| `CRS-08` | Evolução por áudio com IA | Valor real, mas depois de CLN-03 estruturar o prontuário |
| `CRS-09` | Migração assistida de outro sistema | `AI-08` já cobre planilha; avaliar quando a primeira clínica vier de Trinks/Gendo |
| `DSC-03` | Validar com contador regras de NFS-e e de parceria | Pré-requisito de CRS-04 e CRS-05 |
| `DSC-04` | Ler avaliações recentes de Trinks, Gendo e Belasis e listar as dores mais citadas | Alimenta posicionamento e copy |

**Fora do backlog por já existir:** indicação rastreável (`referral_code` + pontos na venda), log do "visualizar como", conteúdo do resumo semanal, confirmação de presença por link.

---

## 5. Decisão de produto em aberto

O artefato reposiciona o produto como "o sistema que enche a agenda e traz a cliente de volta sozinho". O CLAUDE.md define a proposta como **lucro real + não esquecer de chamar a paciente**. As duas convivem (sinal e lembrete reduzem perda; IA economiza tempo), mas a mudança de discurso precisa ser decidida de forma explícita, não herdada do roadmap.

---

### Sobras do redesenho do Início (2026-12-12, sem sprint)

O Início novo (fila "Para fazer agora", próximo atendimento, lucro compacto) já está no código. Ficou de fora:

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `HOME-01` | Barra inferior no celular (Início, Agenda, +, Clientes, Mais) no lugar do menu hambúrguer | `[x]` | — | Ela usa o app em pé, com uma mão; o menu e o "+" ficam no topo, fora do alcance do polegar. Muda o layout do app inteiro. **Feito (até 900px). Verificado no Chrome a 390px com a API de dev; barra oculta no desktop** |
| `HOME-02` | "Seu mês" enxuto: tirar do cartão de conquistas o que a faixa de lucro já mostra | `[x]` | — | Lucro e faturamento aparecem duas vezes na mesma tela. O cartão também ignora o botão de ocultar (só some com a seção toda). **Feito: no mês atual o cartão não repete lucro, faturamento e equilíbrio; em "Mês Anterior" mostra** |
| `HOME-03` | Primeiro acesso com o próximo passo em destaque | `[x]` | — | O checklist atual mostra 6 cartões com o mesmo peso; é na primeira sessão que se ganha ou perde a usuária. **Feito: primeira etapa pendente vai ao topo com "Próximo passo". Verificado com conta de dev sem vendas** |

---

## 6. Definition of Done

Vale a DoD do projeto (ver [BACKLOG_GO_LIVE.md](BACKLOG_GO_LIVE.md) §9), mais:

- [ ] Se envia mensagem: respeita consentimento e opt-out, e tem teste de falha do provedor sem perder o envio
- [ ] Se recebe pagamento da paciente: webhook idempotente, assinatura verificada, dinheiro na `Sale` (I5)
- [ ] Se usa IA: payload sem dado sensível e fallback testado
- [ ] Rodou contra a API e o banco reais, não mock
