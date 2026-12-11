# Backlog — Análise de UX, melhorias e diferenciais (2026-12-10)

**Origem:** relatório "Lumina Manager: análise de UX, melhorias e diferenciais" (Claude Doc, 2026-12-10), feito navegando `luminamanager.com` como **super admin na visão da Clínica Fabiana**, sem testar o celular.

**Auditoria antes de escrever (2026-12-10):** cada bug do relatório foi conferido no código. O relatório foi escrito de fora; parte do que ele aponta já existe, e parte é efeito da visão de super admin, não da tela que a profissional usa. A coluna **Nota** diz qual é qual.

> ⚠️ **Efeito da visão de super admin.** A API age sempre no tenant do JWT (I2). Com o super admin olhando a clínica de outra pessoa, os horários livres são calculados para o tenant do login, e as ações dos cards de outra profissional ficam escondidas de propósito (`isOwn`, commit `9bcc611`). Por isso `RB-01`, `RB-03` e parte de `RB-02` **precisam ser reproduzidos com a login da própria profissional** antes de virar correção.

Status: `[ ]` TODO · `[~]` WIP · `[x]` DONE · `[!]` BLOCKED · `[-]` adiado · `[?]` reproduzir antes de corrigir

---

## Ordem de execução e portões

A ordem vem do relatório e faz sentido: lembrete automático em cima de agenda que oferece horário ocupado só multiplica o erro.

| Fase | Épicos | Portão para avançar |
|---|---|---|
| **1 — Base (30 dias)** | `RB` P0/P1, `RA`, `RV` (venda ligada ao atendimento) | A Clínica Fabiana usa **só o Lumina** (sem caderno nem outro app) por 2 semanas seguidas |
| **2 — Automação** | `RW` (lembrete e sinal), `RV` (caixa), `RC` | 5 clínicas pagando **e** taxa de faltas medida em queda depois dos lembretes |
| **3 — Diferenciais** | `RD`, `RR`, `RP`, `RS` | — |

Lastro na entrevista (`docs/produto/ENTREVISTA.md`): no-show ~20% e ~10 atendimentos/mês. Por isso lembrete automático (`RW`) é o item de maior retorno depois da base. Ele ataca diretamente a perda que a cliente zero mediu.

---

## Já entregue (o relatório não sabia)

| Item do relatório | Estado | Evidência |
|---|---|---|
| Cancelar atendimento pelo card | `[x]` | `a6ae50e`. `tests/test_cancel_appointment.py` cobre: a sessão volta ao saldo do pacote, a reserva sai da agenda |
| Notificação de "nova reserva pelo link" (PWA) | `[x]` | `3a550dd`. Web Push com o app fechado; `tests/test_push.py`. **Falta conferir num aparelho real** |
| Ações Confirmar, Concluir e Falta no card | `[x]` | Existem em `VisualTimelineAgenda.tsx`. Ficam escondidas só em item de outra profissional (`9bcc611`) |
| Registrar quem usou "Entrar como" e quando | `[x]` | `52382e7`, tabela `impersonation_audit`, `tests/test_impersonation.py`. **"O que alterou" não é registrado** → `RS-02` |
| Exportar anamnese em PDF | `[x]` | `76a2077`. Falta conferir no navegador |
| Validar faixas de parcelas sobrepostas | `[x]` | `payment_fee_rule_service._validate_no_overlap` já barra sobreposição **dentro da mesma forma de pagamento**. Ver `RB-09` |
| Código de indicação da paciente | `[~]` | `patients.referral_code` e `referred_by_id` existem. Falta o link próprio e o crédito automático ao comparecer (`RR-05`) |

---

## RB — Bugs do relatório (19)

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RB-01` | P0. Cards da agenda "sem ação nenhuma" | `[x]` | — | **Resolvido como artefato da visão de Super Admin:** as ações existem e aparecem em item da própria profissional. Em item de outra profissional o card agora diz "Agenda de X: só ela pode alterar este atendimento", em vez de ficar mudo. As ações **existem**. O revisor olhou como super admin itens de outra profissional, e lá as ações são escondidas de propósito. Reproduzir com a login da Fabiana. Se confirmar, a tela precisa explicar por que não há ação ("agenda de outra profissional"), em vez de mostrar o card mudo |
| `RB-02` | P0. Modo Ocupado oferece horários que já passaram | `[x]` | — | **Corrigido:** `drop_past_slots` (domínio puro, fuso da profissional, I4) aplicado em `get_free_slots`, então vale também para a página pública. Teste novo em `test_free_slots.py`; os testes de slots e de agendamento público passam contra o Postgres. **Antes era assim:** `AgendaService.get_free_slots` nunca descarta os horários de hoje anteriores a agora. Às 18h31 oferecia o dia inteiro. A parte "ofereceu as 10h ocupadas" provavelmente é a visão de super admin (ver aviso no topo) |
| `RB-03` | P0. Página pública oferece horário que a agenda mostra ocupado | `[x]` | RB-02 | **Não é encaixe duplo.** `tests/test_slots_consistency.py` prova, contra o Postgres, que reserva interna e sessão agendada somem da lista pública do mesmo dia. O que o revisor viu foi a visão de Super Admin. O cálculo junta sessões e reservas do tenant (`get_agenda`), então o encaixe duplo não aparece no código. O próprio relatório pede para conferir a profissional. Reproduzir com o link da Fabiana; se confirmar, é P0 de verdade |
| `RB-04` | P0. Alerta clínico mostra a pergunta, não a resposta | `[x]` | — | **Corrigido:** o alerta agora é "Pergunta: Sim" (yes/no em português). `test_anamnesis_integration` exige o sufixo `: Sim`, contra o Postgres real. **Fichas antigas continuam com só o título:** o resumo é gravado na hora do preenchimento e não é recalculado (decisão consciente: a resposta antiga continua visível na lista de perguntas e respostas). **Antes era assim:** `anamnesis_service` grava `risk_alerts.append(q.title)`. A ficha mostra "Possui alguma alergia...?" em vez de "Alergia: látex". **Induz a erro clínico** |
| `RB-05` | P0. Anamnese na ficha lista "no / yes / no" sem as perguntas, em inglês | `[~]` | — | **Código pronto, falta clicar na ficha com a API real.** `formatAnswer` e `answerRows` (2 testes) alimentam a ficha da paciente, o modal e o PDF; resposta de pergunta removida do modelo continua visível. Era o mesmo problema de `RB-04`, na exibição: a resposta crua `yes`/`no` vaza para a UI. Mostrar pergunta e resposta, em português |
| `RB-06` | P1. O mesmo agendamento aparece como "Confirmado" e "Reserva provisória" | `[x]` | — | Reserva e confirmação eram duas informações verdadeiras com texto contraditório. Agora: "Reserva · venda ainda não registrada" (grade) e "Reserva · sem venda" + selo "Confirmado" (lista). Uma reserva confirmada mostra os dois selos; na lista, só "provisória". Para a profissional, os dois parecem contraditórios. Definir um selo só por estado |
| `RB-07` | P1. Atendimento que passou continua "Agendado" | `[x]` | — | **Novo:** `GET /sessions/awaiting-outcome` e aviso "N atendimentos sem desfecho" no topo da agenda (Concluído / Faltou / Converter em venda). 2 testes novos em `test_cancel_appointment.py` contra o Postgres. Falta clicar na tela. O sistema não pede o desfecho (concluiu, faltou). Sessão sem desfecho não gera retorno (I6) nem baixa de estoque, então a fila de retorno fica cega. Avaliar o `NoShowAlert` atual antes de criar algo novo |
| `RB-08` | P1. Relatório "Próximos 30 dias" mostra 01/12 a 31/12 e esconde reservas | `[x]` | — | O rótulo não mentia: "Próximos 30 dias" é um botão do seletor (o outro é "Filtro Selecionado"). Corrigidos de verdade: o status `PROVISIONAL` morto e o intervalo de 30 dias, que incluía 31. O rótulo não bate com o intervalo. `AppointmentsReportTab` ainda trata o status `PROVISIONAL`, que o backend não usa mais (o certo é `SCHEDULED`); o front de agenda foi corrigido em `a6ae50e`, o de relatórios não |
| `RB-09` | P1. Cinco faixas "1x (à vista)" com taxas diferentes | `[x]` | — | **Causa real:** a tabela não tinha a coluna "Forma", então Pix, débito, crédito, dinheiro e transferência apareciam todos como "1x (à vista)". Agora há a coluna Forma, percentual em pt-BR (`formatPercentPoints`, 2 testes) e taxa fixa por `formatBRL`. A sobreposição **é validada** por forma de pagamento. Cinco linhas "1x" são provavelmente Pix, débito, crédito, dinheiro e transferência. O problema real é de rótulo: a tela não mostra a forma de pagamento de cada faixa. Conferir com o dado da Fabiana |
| `RB-10` | P1. Banner "degustação encerrada" numa clínica Enterprise ativa | `[x]` | — | **Decisão tomada: passe livre.** Nova coluna `clinics.free_pass` (migration `0047`), definida no painel Super Admin (checkbox no formulário da clínica e selo "🎟️ Passe livre" na lista). Com ela, `BillingService.get_status` devolve assinatura ativa e `is_free_pass`, e o banner some. 3 testes novos em `tests/test_free_pass.py` (serviço e API contra o Postgres). **Causa raiz:** `clinics.plan` e `subscriptions` eram duas fontes de verdade; o plano `enterprise` é só rótulo e não dá acesso, o passe livre é o que dá. Pendentes de outra natureza: "30 dias grátis" oferecido a quem já teve teste e o "Clínica Principal" fixo no menu. Falta clicar no painel |
| `RB-11` | P1. "Sugerir mensagem" com IA cai sempre no texto padrão | `[!]` | RS-03 | **Sem mudança de código:** a tela já diz "Texto padrão (a sugestão automática não está disponível agora)", que é o comportamento desenhado. **Bloqueado por configuração de produção** (`AI_PROVIDER` e a chave do provedor), que não é código. `AI_PROVIDER` é opcional e, sem ele, o sistema usa o texto fixo de propósito. Provavelmente falta configurar em produção (operação, não código). A tela deveria dizer "sugestão automática desligada" em vez de parecer erro |
| `RB-12` | P1. A página de planos promete recursos que não existem | `[x]` | RW-01 | "Assinatura eletrônica na tela" **existe** (`SignatureCanvas`, TCLE): o "Sem termo formal" aparece quando o modelo não tem texto de TCLE. A confirmação "anti-no-show" era manual por link; o texto do plano agora diz isso (`pricing.py`). Promete "assinatura eletrônica na tela" e "confirmação anti-no-show". A anamnese tem assinatura e TCLE (`signature_image`, `tcle_accepted`); a confirmação automática não existe. Ajustar a promessa ao que existe hoje: prometer o que não existe é o pior tipo de número errado |
| `RB-13` | P2. "Inativas há 60 dias" inclui quem nunca fez procedimento; mensagem usa o nome completo | `[~]` | — | Primeiro nome nas 4 mensagens do front (`firstName`, 1 teste). Falta separar "nunca fez procedimento" de "inativa" → `RR-04`. São públicos diferentes, com mensagens diferentes (`RR-04`). Primeiro nome na mensagem: "Oi, Juliana!" |
| `RB-14` | P2. Selo "Maturidade 100% • Alta performance" com R$ 0 no mês | `[x]` | — | O selo falava de desempenho e media só o cadastro. Agora diz "Configuração 100% concluída" e "Configuração da sua Clínica". `OnboardingChecklist`. Um selo falso tira a credibilidade dos números verdadeiros da tela (corolário do princípio de produto) |
| `RB-15` | P2. "7 dias" mostra 8 dias | `[~]` | — | **Código pronto (hoje + 6), sem teste automatizado; falta clicar na agenda.** **Antes era assim:** `AgendaView` faz `hoje + 7` com os dois extremos incluídos. Uma linha |
| `RB-16` | P2. Formatação: "Quinta-Feira, 10 De Dezembro", "R$ 200.00", "0.0000%", "Economize 18.75%", datas ISO, "+ + Abrir Frasco", "#207/09/2026" | `[~]` | — | Corrigidos: data do Início sem "Capitalize" em todas as palavras, "R$ 200.00" do simulador, "Economize 18.75%", percentuais e taxa fixa das taxas, "+ + Abrir Frasco", datas ISO do resumo semanal. **Não localizei** o "#207/09/2026" no código; precisa do local exato. Barato e visível. Dinheiro sempre por `formatBRL` e percentual por `formatRate` (I1); nunca `toFixed` |
| `RB-17` | P2. Rota inexistente volta ao Início sem aviso; equipe mostra a mesma pessoa duas vezes | `[~]` | — | Página "Página não encontrada" no lugar do redirecionamento silencioso, e o seletor de equipe mostra papel (e e-mail quando o nome repete). Falta clicar. `router.tsx` tem `path: "*"` → `Navigate /dashboard`. Criar uma página "não encontrada". O nome duplicado no seletor precisa do perfil ao lado (admin ou profissional) |
| `RB-18` | P2. Início faz ~20 chamadas; telas ficam 2-3 s em "Carregando…" | `[~]` | — | Causa achada num ponto: `/bookings/pending` era lida por duas telas com `staleTime` 0 e disparava duas chamadas; agora 30 s. A repetição de `/dashboard` e o tempo de resposta **não foram investigados** (precisa medir no navegador). Um endpoint agregado para o Início e cache curto. Se a API estiver no plano gratuito do Render, a primeira chamada fria pesa mais que o código |
| `RB-19` | P2. Ficha: letra "T" solta acima do nome e abas cortadas ("Clube V…") | `[~]` | — | Avatar sem CSS (a classe não existia) e abas cortadas sem pista: agora o avatar é um círculo com a inicial e as abas têm fade à direita indicando rolagem. Falta ver no celular. Avatar sem estilo. Em tela estreita, trocar as abas por um seletor |
| `RB-20` | **P0, achado construindo o caixa (não estava no relatório).** Cancelar uma venda falhava no banco | `[x]` | — | O tipo nativo `sale_status` do Postgres (criado na `0002`) só tinha `ACTIVE` e `REFUNDED`, mas o modelo e o serviço cancelam com `CANCELLED`: `POST /sales/{id}/cancel` dava erro 500 ("invalid input value for enum sale_status"). Os testes de cancelamento usavam mocks, por isso nunca apareceu. **Corrigido pela migration `0051`** (`ADD VALUE` em `autocommit_block`). **Auditei todos os enums do banco contra o código: só esse divergia.** Duas travas novas em `tests/test_enums_banco.py`: cada `Enum` do SQLAlchemy comparado, no Postgres real, com o tipo nativo; e cancelar/estornar venda de verdade. **Em produção:** a venda cancelada nunca chegou a existir; vale conferir se houve tentativas de cancelamento com erro nos logs. |

---

## RA — Agenda e agendamento

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RA-01` | **Duração no procedimento** | `[x]` | — | **Entregue (migration `0048`).** `procedures.duration_minutes` opcional (5 a 480; vazio = horário padrão da agenda, sem valor inventado para o que já existe). O domínio puro de horários livres agora aloca cada compromisso pela duração do seu procedimento e só oferece onde o procedimento pedido cabe inteiro; Modo Ocupado, página pública, reserva e remarcação recebem `procedure_id`. 8 testes novos (3 puros, 5 contra o Postgres, incluindo reserva recusada com 409 quando não cabe). Formulário de procedimento tem o campo. Falta clicar. **Capacidade, não configuração.** Hoje só existe `slot_duration_minutes` global em `financial_settings`. Sem duração por procedimento, a agenda inteligente, o Modo Ocupado e os encaixes da página pública não funcionam. É o pré-requisito de metade deste épico; decidir antes de codar o resto |
| `RA-02` | Novo agendamento com cliente do cadastro e procedimento do catálogo | `[~]` | RA-01 | **Código pronto, falta clicar com a API real.** O modal agora escolhe a cliente do cadastro (`PatientPicker`) ou um contato novo com nome e WhatsApp, e o procedimento do catálogo (mostra a duração). O backend já aceitava `patient_id`, `patient_phone` e `procedure_id`. Com isso o "Converter em venda" já leva cliente e procedimento. Sem teste automatizado do modal. Hoje `NewBookingModal` só tem um campo de texto livre (`patient_name_hint`). Busca de cliente com cadastro rápido (nome e WhatsApp) no mesmo campo; o procedimento preenche duração, valor e profissional |
| `RA-03` | Painel do agendamento ao tocar no card | `[~]` | RA-02 | **Em parte, sem painel.** O card já tem todos os botões (Confirmar, WhatsApp, Concluir e cobrar, Faltou, Remarcar, Cancelar) e agora mostra o alerta clínico (`RC-02`). **Falta** o painel de detalhes ao tocar, com valor do procedimento. Mostra cliente, procedimento, valor e **alertas da anamnese** (depende de `RB-04`), com Confirmar, Concluir e cobrar, Faltou, Remarcar, Cancelar e WhatsApp num lugar só |
| `RA-04` | Horário de funcionamento por dia, almoço, folgas, feriados e bloqueios avulsos | `[~]` | — | **Backend entregue e testado; tela pronta, falta clicar com a API real.** Duas tabelas novas com RLS (`work_days`, `schedule_blocks`; migration `0049`; passa no teste de arquitetura). `PUT /schedule/hours` (7 dias, cada um aberto/fechado, expediente e almoço), `POST/GET/DELETE /schedule/blocks` (folga, feriado e bloqueio parcial, em instantes UTC). O cálculo de horários livres (domínio puro, 4 testes) respeita dia fechado, almoço e bloqueios; vale para o link público e o Modo Ocupado (5 testes contra o Postgres, incluindo "domingo fechado não oferece nada" e "bloqueio removido devolve os horários"). Sem configuração, nada muda (janela padrão em todos os dias). Tela nova `/agenda/horarios`, ligada à agenda pelo botão "Horários e folgas". **Falta:** a grade da agenda interna ainda mostra 8h às 20h fixo (`OPERATING_HOURS`), e atendimentos já marcados em dia que depois virou folga não são avisados. **Capacidade (tabela nova).** Hoje existe só um início e um fim globais (`work_start_time`/`work_end_time`). A página pública oferece domingo |
| `RA-05` | Grade de 15 ou 30 minutos, respeitando a duração | `[ ]` | RA-01 | A grade fixa de 1 hora trata limpeza de pele e drenagem como se ocupassem o mesmo tempo |
| `RA-06` | Remarcar (escolher novo horário) a partir do card | `[~]` | RA-03 | **Código pronto, falta clicar.** Botão "Remarcar" nos cards: escolhe o dia e um dos horários livres para aquele procedimento (o próprio atendimento não bloqueia o novo horário: `exclude_item_id`). Remarcar zera a confirmação, que valia para o horário antigo; remarcar para o mesmo horário mantém. 2 testes contra o Postgres (`test_reschedule.py`). **Falta** avisar a cliente pelo WhatsApp (hoje só um aviso na tela) e arrastar para remarcar. Hoje só a paciente remarca, pelo link dela. Depois disso: arrastar para remarcar, com aviso à cliente (fase 3) |
| `RA-07` | Repetir agendamento (pacote de N sessões semanais) em um passo | `[ ]` | RA-02 | O pacote já cria as sessões, mas elas são agendadas uma a uma |
| `RA-08` | Visão semanal em colunas e uma coluna por profissional na visão da clínica | `[-]` | RA-05 | Adiado para a fase 3: a cliente-alvo é autônoma |
| `RA-09` | Esconder "Remoto/Videochamada" por padrão e tirar "(Provisório)" do botão principal | `[~]` | — | **Feito:** botão "Novo agendamento" (sem "Provisório"), título e texto do modal sem "provisório", remoto virou uma caixa de seleção em vez de dois botões grandes. **Falta:** esconder "Remoto" por padrão conforme o perfil da clínica. Quase nenhum procedimento estético é remoto; "provisório" no título faz o agendamento parecer de mentira |
| `RA-10` | Modo Ocupado: no máximo 3 opções na mensagem e um link para a cliente escolher | `[~]` | RB-02, RA-01 | Modo Ocupado: no máximo **3 opções** na mensagem (manhã, tarde e fim do dia) e escolhe o procedimento antes. **Falta** o link para a cliente escolher. **Parte feita:** o Modo Ocupado escolhe o procedimento antes e só mostra horários em que ele cabe. **Falta:** no máximo 3 opções na mensagem e o link para a cliente escolher. Uma lista de 20 horários passa a impressão de agenda vazia. Escolher o procedimento antes, para calcular encaixes corretos |

## RV — Venda, caixa e financeiro

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RV-01` | **"Concluir e cobrar"** a partir do atendimento | `[~]` | RA-03 | **Código pronto, falta clicar com a API real.** O botão da reserva diz "Concluir e cobrar" (horário passado) ou "Cobrar agora" (futuro) e abre a venda com cliente e procedimento; no passado, registrar a venda também conclui o atendimento. Se o segundo passo falhar, a venda existe e o atendimento cai em "sem desfecho". **Bug achado no caminho e corrigido:** ao converter reserva em venda, a sessão nascia `SCHEDULED` sem data e o atendimento **sumia da agenda** na hora de cobrar. Agora a primeira sessão herda horário, modalidade e confirmação da reserva (`test_booking_to_sale.py`, 2 testes contra o Postgres). **Falta** o PIX copia e cola e o recibo (`RV-04`). O ciclo agendar → atender → cobrar está quebrado; o relatório aponta isso como a falha principal. A venda já nasce com cliente, procedimento, profissional e valor. Dinheiro vive na `Sale`, nunca na `Session` (I5) |
| `RV-02` | Pagamento dividido (parte Pix, parte cartão) | `[ ]` | — | **Capacidade:** hoje a venda tem uma forma de pagamento só. Desconto e parcelas **já existem** |
| `RV-03` | Data retroativa na venda | `[ ]` | — | Lançar a venda de ontem esquecida. Cuidado com o snapshot (I3) e com o fuso (I4) |
| `RV-04` | Recibo pelo WhatsApp e sugestão da data de retorno ao fechar a venda | `[~]` | RV-01 | **Entregue, com uma ressalva que só você resolve:** o Pix copia e cola gerado **não foi lido por um app de banco real**. O CRC bate com o vetor padrão (`123456789` → `29B1`) e o TLV é consistente (22 testes), mas só pagar de verdade prova. **Teste com R$ 1,00 antes de usar.** O que existe: chave Pix da profissional (`professionals.pix_key`, migration `0050`, validada: CPF/CNPJ, +55, e-mail ou aleatória), `GET /sales/{id}/receipt` (recibo e, se a venda for Pix e houver chave, cobrança com o copia e cola e o valor do `gross_amount`), e na confirmação da venda e do pacote: copiar o Pix, enviar cobrança e recibo no WhatsApp (abre direto só com consentimento; senão copia o texto). Cadastro da chave em Financeiro › Modelo & Taxas. **Limite (I7), dito na tela:** é Pix **estático**, o banco recebe mas o sistema não é avisado; a conferência continua manual. Confirmação automática exigiria Pix dinâmico de um PSP (por exemplo o Asaas, que já está integrado para as assinaturas) e é outra task. `PostSaleRebookingPrompt` já sugere o retorno; falta o recibo |
| `RV-05` | Caixa do dia: entradas por forma de pagamento, saídas, a receber e fechamento | `[~]` | RV-01 | **Entregue só com vendas; falta clicar com a API real.** `GET /cash/day?date=` (domínio puro `cash_day.py`, 3 testes + 2 contra o Postgres) e a tela `/caixa` (item "Caixa do dia" no menu, navegação por dia, imprimir para fechar). Mostra vendido, **entra no dia** (Pix, débito, dinheiro, transferência), **a receber** (crédito), taxas, lucro realizado e a quebra por forma de pagamento; canceladas e estornadas ficam fora dos totais e aparecem numa linha à parte. **É previsão, não extrato (I7), e a tela diz isso:** o sistema não lê o banco. **Saídas: agora existem via `RV-06`.** Antes não havia: só existem custos fixos mensais e insumos, nenhuma despesa do dia, e um número de "saída" inventado seria pior que nenhum → depende de `RV-06` (despesa variável). "Fechamento" aqui é o relatório do dia (não há fechamento gravado e travado). **Capacidade.** Renomear "Financeiro" para "Configurações financeiras"; o Caixa é tela nova |
| `RV-06` | Despesas fixas com total e vencimento; aceitar despesa variável | `[~]` | — | **Entregue, falta clicar com a API real. Decisão sua pendente no fim.** (1) **Vencimento e total das fixas:** coluna `fixed_expenses.due_day` (1-31, opcional; vazio = não informado), campo no formulário, "vence dia N" na lista, e `GET /fixed-expenses/summary` com o total mensal (a anual entra dividida por 12, reusando `monthly_equivalent`, a mesma conta do ponto de equilíbrio) mostrado no topo. (2) **Despesa variável:** tabela nova `variable_expenses` com RLS (migration `0052`), `POST/GET/DELETE /variable-expenses` (valor como texto, vírgula aceita, float e zero recusados; lista por mês com total), e aba "Do dia a dia" em Despesas. (3) **Caixa do dia agora tem saídas:** `expenses_total`, contagem e **saldo previsto** (entra no dia menos as saídas) no `GET /cash/day`, com os KPIs na tela; fecha a ressalva do `RV-05`. 14 testes (puros e contra o Postgres), incluindo saldo negativo. **Decisão sua:** a despesa avulsa **não entra** no "Lucro real do mês" do Início nem no ponto de equilíbrio: mexer no número principal do produto é decisão de produto, não de acabamento. Hoje o lucro do Início ignora o que você gastou no dia a dia; se isso te incomoda, é o próximo passo (`RV-06b`). — |
| `RV-07` | Simulador com imposto (MEI ou Simples), comissão e custo da hora | `[~]` | — | **Imposto e custo do tempo entregues; comissão e relatório ficam fora. Falta clicar.** O simulador ganhou um bloco **separado e rotulado como estimativa** (I7): imposto sobre o faturamento (alíquota opcional, vírgula e % aceitos) e **custo do tempo** = despesas fixas do mês ÷ horas de expediente do mês × duração do procedimento (usa a duração do `RA-01`; sem ela usa a padrão da agenda e **avisa**). Sem expediente definido, explica em vez de inventar o custo da hora. Domínio puro em `price_estimates.py` (7 testes) e 5 testes contra o Postgres. **Não toca no lucro da venda real:** um teste prova que a venda criada tem o lucro do cálculo, sem imposto nem custo do tempo (I3). **Limite dito na tela:** o custo é por hora *disponível*; se a agenda não enche, a hora realmente trabalhada custa mais. MEI (valor fixo mensal) entra em Despesas Fixas, não como alíquota. Comissão não foi adicionada: já existe o repasse (`split`) no cálculo. Sem isso, "precisão contábil" promete mais do que entrega (I7) |
| `RV-08` | Relatórios: um gráfico mês a mês e uma tabela por procedimento, no lugar de 8 cards repetidos | `[ ]` | — | — |
| `RV-09` | NFS-e como módulo opcional | `[-]` | — | Trinks e Gendo cobram à parte. Adiado: integração fiscal por município é investimento grande; só depois do portão da fase 2 |

## RW — Confirmação e WhatsApp automático

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RW-00` | **Decisão: API oficial da Meta ou integração não oficial** | `[ ]` | — | Decisão de negócio, antes da técnica. A oficial cobra por mensagem de modelo e exige a conta comercial (BM); a não oficial é gratuita, mas pode bloquear o número da cliente. Recomendação do relatório: oficial, com custo embutido no plano e limite mensal. **Porta:** se o custo por mensagem não couber no plano de R$ 50, o lembrete fica restrito ao plano mais caro |
| `RW-01` | Lembrete automático na véspera e 2 h antes, com Confirmar e Remarcar | `[ ]` | RW-00, RB-02 | **O recurso que mais reduz falta** (no-show de ~20% na entrevista). Hoje todo envio é clique a clique. Não existe agendador de tarefas (só `jobs/retention_health.py`); é preciso definir onde o job roda |
| `RW-02` | A resposta da cliente muda o status na agenda sozinha | `[ ]` | RW-01 | A confirmação pelo link já existe (PV-01); falta pela resposta no WhatsApp |
| `RW-03` | Sinal via Pix no agendamento público | `[ ]` | — | O Asaas já está integrado para assinaturas. Gendo, Belasis e InfinitePay cobram sinal. Medir a taxa de falta antes e depois |
| `RW-04` | Lista de espera avisada quando alguém cancela | `[ ]` | RW-01 | Não existe hoje |
| `RW-05` | Medir a taxa de faltas antes e depois dos lembretes | `[ ]` | RW-01 | **É o portão da fase 2.** Sem a medição, não há como saber se o lembrete funcionou |

## RC — Ficha da cliente e prontuário

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RC-01` | Linha do tempo na ficha: atendimentos, vendas, pacotes, fotos, anamneses e mensagens | `[ ]` | — | O relatório diz que falta histórico |
| `RC-02` | Alerta clínico no topo da ficha **e no card da agenda** | `[~]` | RB-04 | **Agenda feita:** `AgendaItemOut.risk_alerts` preenchido com UMA consulta para a agenda inteira (sem N consultas); o card mostra "Atenção: Possui alergia?: Sim". `test_agenda_risk_alerts.py` contra o Postgres. **Falta** o alerta no topo da ficha da paciente. A profissional vê o alerta antes de atender, não depois de abrir a ficha |
| `RC-03` | Aviso de cliente duplicada (mesmo telefone) e opção de mesclar | `[~]` | — | **Aviso, lista e mesclagem entregues; falta clicar.** (1) Ao cadastrar, aviso (**nunca bloqueio**: família divide telefone) de que já existe cliente com o telefone, com link para a ficha. (2) `/pacientes/duplicadas`, ligada por um aviso em Pacientes: cadastros ativos com o mesmo telefone, com nº de vendas de cada um. (3) `POST /patients/{id}/merge`: move **vendas, reservas, fichas de anamnese, fotos, pontos e oportunidades de retorno** e repassa indicações para a principal, em uma transação; a duplicada fica **desativada (não apagada)**, sem telefone nem código de indicação (as buscas passam a achar só a principal); notas, e-mail e nascimento que faltavam vêm da duplicada; pontos somam e o nível VIP é recalculado. **LGPD:** vale a regra mais restritiva (quem pediu para sair em qualquer ficha não recebe mais; a mesclagem nunca concede consentimento); anonimizada não mescla. 10 testes contra o Postgres. **Limites:** só detecta por **telefone** (mesma pessoa com telefones diferentes não aparece); **não dá para desfazer**, e a tela avisa. Não há trilha de auditoria da mesclagem além da nota na ficha desativada. Não existe hoje. Mesclar mexe em vendas e retornos: tratar como capacidade |
| `RC-04` | Telefone formatado (+55 87 98813-0231) | `[x]` | — | Telefone em `+55 87 98813-0231` na lista e na ficha (`formatPhoneBR`, 3 testes). Número de outro país (`+1 ...`) volta como veio: o normalizador do WhatsApp o leria como brasileiro. — |
| `RC-05` | Anamnese por procedimento (hoje uma ficha só para tudo) | `[ ]` | — | Ver se cabe em `BACKLOG_ANAMNESE_E_GESTAO_CLINICA.md` antes de duplicar |
| `RC-06` | Foto de antes com a anterior em transparência, para repetir o ângulo | `[-]` | — | Fase 3 |
| `RC-07` | Evolução ditada por voz, transcrita na ficha | `[-]` | — | Fase 3; ver `BACKLOG_IA.md` |

## RR — Relacionamento e marketing

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RR-01` | Unificar "Quem chamar hoje?" e as abas de Disparos em uma tela de Relacionamento com filas | `[ ]` | — | As duas telas se sobrepõem. Filas: retorno, aniversário, inativas, pacotes parados |
| `RR-02` | "Enviar para a próxima" no envio 1 a 1 | `[ ]` | — | Disparar em sequência sem voltar à lista. Economiza tempo, sem custo de API |
| `RR-03` | Modelos de campanha por área (facial, corporal, depilação, harmonização) | `[ ]` | RD-04 | Hoje "Botox Day" aparece para quem não faz injetável |
| `RR-04` | Separar "nunca fez procedimento" (lead) de "inativa" (ex-cliente) | `[~]` | — | Mensagens separadas: quem **nunca foi atendida** recebe um primeiro contato ("que tal agendar uma avaliação"), não "faz um tempo que não nos vemos" (`reengagementMessage`, 2 testes). **Falta:** separar as duas filas na tela (hoje `Inativas` ainda mostra as duas). É a correção de `RB-13` no modelo. A mensagem certa é diferente para cada uma |
| `RR-05` | Link próprio de indicação, com pontos creditados quando a amiga comparece | `[ ]` | — | `referral_code` e `referred_by_id` já existem; falta o link e o gatilho |
| `RR-06` | Cuidados pós-procedimento ao concluir, pergunta de satisfação em 2 dias, pedido de avaliação no Google para quem respondeu bem | `[ ]` | RW-01 | Depende do envio automático. Campo de cuidados por procedimento não existe |
| `RR-07` | Cruzar horários vagos com clientes na janela de retorno ("4 vagas na quinta, 6 clientes para chamar") | `[ ]` | RA-04, RR-01 | É a fila de retorno, que já existe, virando vaga preenchida. Base do diferencial `RD-01` |

## RN — Navegação, Início e acabamento

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RN-01` | Menu em 5 itens (Hoje, Agenda, Clientes, Caixa, Relacionamento) e item Configurações | `[ ]` | RV-05 | Hoje "Financeiro" abre configurações e o Clube VIP está em dois lugares |
| `RN-02` | Clube VIP num lugar só | `[ ]` | — | Existe em `/catalogo-vip` e numa aba de `/financeiro` |
| `RN-03` | Início sem números repetidos: atendimentos com ação, uma linha de KPIs, "3 coisas para fazer agora" | `[ ]` | RB-18 | Faturamento, lucro e ponto de equilíbrio aparecem duas vezes. Parte da reorganização foi feita em 2026-12-09 (agenda no topo, atalhos de cadastro) |
| `RN-04` | Meta sugerida pelo histórico (média de 3 meses + 10%) | `[ ]` | — | No lugar de botões fixos de R$ 5 mil a R$ 50 mil |
| `RN-05` | "Pacientes" ou "clientes": uma opção nas configurações | `[ ]` | — | Configuração, não capacidade |
| `RN-06` | Botão "Painel SaaS" só para super admin; "Avisos" com cara de interruptor | `[ ]` | — | — |
| `RN-07` | Banner de fim de teste como faixa fina | `[ ]` | RB-10 | Hoje ocupa ~100 px em todas as telas |
| `RN-08` | Barra inferior no celular (Hoje, Agenda, +, Clientes, Caixa) | `[ ]` | RN-01 | Ela usa o sistema em pé, entre atendimentos. O relatório não testou o celular |
| `RN-09` | Tela "Meu dia" às 7h: atendimentos, quem não confirmou, alertas e materiais da ficha técnica | `[ ]` | RC-02 | — |

## RP — Página pública de agendamento

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RP-01` | Nome fantasia e logo da clínica, não "Plataforma Lumina" | `[ ]` | — | — |
| `RP-02` | Instagram, endereço com mapa, avaliações do Google, fotos reais | `[ ]` | — | O relatório diz que o campo do Google já existe na personalização; **não encontrei no backend**. Conferir antes |
| `RP-03` | Duração, descrição e preparo de cada procedimento | `[~]` | RA-01 | **Parte feita:** a duração aparece no cartão e na lista de procedimentos da página pública. Falta descrição curta e preparo. — |
| `RP-04` | Esconder busca e lista quando houver poucos serviços | `[x]` | — | Busca e lista suspensa só aparecem com mais serviços do que cabem numa página (6). Falta clicar. Hoje são dois seletores para um serviço só |
| `RP-05` | Depois de agendar: "Adicionar à agenda", política de cancelamento | `[~]` | — | `.ics` (Apple Agenda e Outlook; `lib/calendar.ts`, 3 testes) e o link do Google Agenda agora usam a **duração real** do procedimento (antes 1 h fixa). **Não há política de cancelamento:** não existe o campo e não vou inventar um texto de política. Remarcar e cancelar pelo link **já existem** (`/bookings/{id}/reschedule` e `/cancel`) |

## RD — Diferenciais

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RD-01` | Agenda que se enche sozinha: vagas × janela de retorno, mensagem com horário oferecido | `[ ]` | RR-07, RW-01 | O diferencial mais forte do relatório: junta o que só o Lumina tem (fila de retorno) com automação |
| `RD-02` | Secretária com IA no WhatsApp (módulo pago) | `[ ]` | RW-00, RW-01 | Responde preço, endereço, preparo e horários; passa para a profissional em reação, reclamação ou dúvida clínica. **A IA nunca calcula dinheiro** (regra de `BACKLOG_IA.md`) |
| `RD-03` | Plano de tratamento com orçamento compartilhável e aceite que cria o pacote | `[ ]` | RW-03 | Aumenta o ticket e reduz a negociação no WhatsApp |
| `RD-04` | Sistema adaptado por profissão (esteticista, biomédica, enfermeira, fisio, médica, dentista) | `[ ]` | — | Resolve o "posicionamento dividido": catálogo, campanhas, estoque e anamnese mudam por formação. Não sugerir injetável a quem não declarou fazer (Nota Técnica Anvisa 2/2024 suspensa em 23/09/2026, em reavaliação) |
| `RD-05` | Estoque para quem não faz injetável (cosméticos de cabine, ácidos, cera, descartáveis, revenda) | `[ ]` | RD-04 | Hoje as categorias são só de injetáveis |
| `RD-06` | Preço sugerido por região | `[-]` | — | R$ 180 por limpeza de pele não vale igual para São Paulo e Garanhuns. Adiado: falta fonte de dado confiável; um preço errado é pior que nenhum |
| `RD-07` | Prontuário visual: mapa do rosto e do corpo, termo assinado no celular, PDF para a cliente | `[-]` | RC-06 | Fase 3 |

## RS — Painel SaaS e operação

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `RS-01` | Métricas do negócio: MRR, clínicas em teste e dias restantes, último acesso, agendamentos e vendas por clínica, risco de cancelamento | `[ ]` | — | O produto mede o ROI da profissional com rigor e nada sobre si mesmo (corolário 3 da skill de escopo) |
| `RS-02` | "Entrar como": registrar também **o que** foi alterado | `[ ]` | — | Quem e quando já são registrados (`52382e7`). Falta o quê, por LGPD |
| `RS-03` | Configurar `AI_PROVIDER` em produção | `[ ]` | — | Operação. Fecha `RB-11` se for só isso |

---

## Code review da branch (2026-12-10)

Revisão de `main..HEAD` antes do push: 4 achados relevantes e 4 menores. **6 corrigidos** (testes em `tests/test_review_fixes.py`) e 2 registrados abaixo, com o motivo de não terem sido mudados.

| Achado | Estado | Nota |
|---|:--:|---|
| Reserva cancelada/convertida podia virar venda e ganhar sessão viva na agenda | `[x]` | `POST /sales` com `booking_id` agora exige reserva `SCHEDULED`; senão 409. A venda herda o horário da reserva (`RV-01`), então isto criaria atendimento vivo |
| Remarcar pelo **link da paciente** não zerava a confirmação | `[x]` | `reschedule_by_token` agora zera `confirmed_at` quando o horário muda, como o `update()` do lado da profissional |
| Recibo/Pix de venda cancelada ou estornada | `[x]` | `GET /sales/{id}/receipt` devolve 409 se a venda não está ativa; não gera cobrança com o valor de uma venda cancelada |
| Valor de despesa acima do limite da coluna dava 500 | `[x]` | 422 acima de R$ 9.999.999.999,99 |
| Identificadores de código em português nos validadores | `[x]` | Renomeados para inglês (CLAUDE.md: "Banco, código, API: inglês") |
| Aviso "sem desfecho" prometia fila de retorno para reserva | `[x]` | Texto corrigido. **A lacuna real continua:** ver `RR-08` |
| Falta em **reserva sem venda** não gera oportunidade de retorno (I6) | `[ ]` | `RR-08`. A oportunidade nasce de `sale_item`; uma reserva não tem. Quem falta a uma reserva nunca entra em "Quem chamar hoje?". **Capacidade, não ajuste:** exige oportunidade sem origem em venda (decidir antes de codar) |
| Total das fixas conta despesa com início futuro | `[ ]` | **Comportamento antigo do dashboard, não da branch:** `list_active()` filtra só `active_to`, ignora `active_from`. O total novo usa a mesma seleção, então **concorda** com o ponto de equilíbrio; mudar só o total faria os dois divergirem. Corrigir os dois juntos (`RB-21`) |
| Bloqueio de dia inteiro usa o fuso do **aparelho**, não o da profissional (I4) | `[ ]` | Mesma suposição de outros formulários (novo agendamento, remarcar). Só aparece se o aparelho estiver em fuso diferente da profissional. Correção: o backend montar o intervalo a partir de datas (`RA-04b`) |

---

## Revisão de 11/12/2026 (a primeira cliente real, Clínica Fabiana, já está usando)

O relatório foi atualizado depois do deploy: 7 dos 19 problemas resolvidos, 8 em parte, 4 iguais, e **7 novos**. A clínica recebeu os primeiros agendamentos pelo link e achou o sistema fácil.

| # | Prioridade | O que acontece | Estado | Nota |
|---|:--:|---|:--:|---|
| `N1` | P0 | Página pública: a sexta aparecia destacada, mas a data escolhida era sábado | `[x]` | **Causa:** `new Date().toISOString().split("T")[0]` é a data em **UTC**; no Brasil, depois das 21h já é "amanhã", e cada dia saía +1. Corrigido em 4 telas com `formatLocalDate`/`localDateAfter` (público, remarcação pelo link, fotos da paciente). O teste fixa o fuso em `America/Sao_Paulo` e simula 23h30 para reproduzir o erro em qualquer máquina. **Fica `RB-22`:** `FixedExpenseService.archive` e o `active_from` padrão usam `date.today()` (data do servidor) |
| `N2` | P0 | "Pacientes" vazio apesar de agendamentos pelo link | `[x]` | **Não era bug de cadastro:** `test_public_booking_creates_patient.py` prova, no Postgres, que quem agenda pelo link **vira cliente** (telefone em E.164, consentimento, reserva ligada) e que agendar de novo com o mesmo telefone não duplica. **Causa real:** "Entrar como clínica" pegava o **primeiro usuário** da clínica; com duas contas de mesmo nome (administradora e profissional), podia entrar na que tem agenda e pacientes vazios. Agora, com mais de uma conta, a tela pergunta qual (papel e e-mail). Explica também parte do `RB-01` e do `RB-03` |
| `N3` | P1 | Voltar para dias anteriores: grade vazia (0% ocupado) e "Agendar neste horário" no passado | `[x]` | As setas moviam o dia para **fora da faixa carregada**, sem dados. O dia selecionado agora vive no pai e sair da faixa **amplia o período**; horário que já passou não oferece agendar. Falta clicar |
| `N4` | P1 | Sem horário salvo, vale o padrão em todos os dias (domingo incluso); a grade ia até 20h | `[x]` | Aviso na agenda enquanto o horário não for salvo, com atalho. A grade passa a usar o expediente configurado (e nunca esconde um atendimento fora dele; 6 testes). **Ação sua:** pedir à Fabiana para salvar o horário |
| `N5` | P2 | Card de agendamentos a confirmar mostrava "Procedimento" | `[x]` | Todo `BookingOut` saía com `patient_name` e `procedure_name` vazios (o modelo só tem as relações). Corrigido e testado |
| `N6` | P2 | Aba Amanhã dizia "hoje"; mensagem com 20 horários; "totalmente ocupada" depois do expediente | `[x]` | A mensagem diz "hoje", "amanhã" ou "na quinta (12/12)" e oferece até 3 horários. Um teste antigo **cravava o erro** (esperava "hoje" para um dia de 2031) e foi corrigido. O texto de "sem horário" não afirma "ocupada" quando o dia pode só ter acabado |
| `N7` | P2 | "Concluir e cobrar" levava o nome da cliente na URL | `[x]` | O nome só viaja no `state` da navegação (não vai ao histórico nem aos logs); a URL leva só os ids |

**Dos itens anteriores:**

| Item | Estado | Nota |
|---|:--:|---|
| Alerta no topo da ficha sem a resposta | `[x]` | Meu ajuste valia só para fichas novas. A migration `0053` reescreve o resumo das fichas existentes (31 no banco de dev: "Está gestante…?" → "Está gestante…?: Sim"), idempotente. A regra do gatilho virou função pura única (`domain/anamnesis/risk.py`) usada pelo serviço e pela migration |
| Simulador mostrava `0.0000%` | `[x]` | A taxa da maquininha usa `formatRate`. **Continua sem imposto nem custo da hora:** `RV-07` |
| Início fazia `/dashboard` em dobro | `[~]` | O cartão filho reaproveita o dado recém-carregado (não usa cache velho). As outras chamadas (19 no total) **não foram investigadas** |
| Clientes duplicadas | `[ ]` | `RC-03` |
| Sugestão de mensagem com IA | `[!]` | `RB-11`: configuração de produção |
| Aviso de teste encerrado | `[x]` | `RB-10`: passe livre. **Depende de você marcar a clínica** no painel Super Admin |
| Relatório de agendamentos | `[?]` | `RB-08`: provavelmente o mesmo "Entrar como" na conta errada. Refazer a conferência logado como a profissional |
