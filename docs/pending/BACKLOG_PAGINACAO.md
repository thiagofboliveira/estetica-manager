# Backlog — Paginação e tela de venda

**Origem:** pedido direto do usuário em 2026-12-07. **Estado:** PG-01..PG-12 concluídos e conferidos no Chrome contra a API real (2026-12-07). Sobram só os itens da nota abaixo.

Auditoria antes de escrever: pacientes, procedimentos, ranking e reengajamento **já paginavam** (cada um com seu próprio bloco duplicado). **Não existe listagem de vendas** (só `GET /sales/{id}`), então não há o que paginar ali. Os demais `list[...]` abaixo devolvem a lista inteira.

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `PG-01` | Componente `ui/Pagination` único | `[x]` | — | Havia 4 cópias do mesmo `<nav>`. Rola ao topo ao trocar de página; some com 1 página. Clicado no Chrome com a API real |
| `PG-02` | Pacientes, procedimentos e ranking usam `Pagination` | `[x]` | PG-01 | `tsc` e 66 testes passam; falta clicar |
| `PG-03` | Reengajamento usa `Pagination` | `[-]` | PG-01 | Fica de fora: o total é o maior de duas listas, e o resumo "N pacientes" do componente mostraria um número que não existe (I7) |
| `PG-04` | Envelope `{items,total_count,page,page_size}` em `GET /anamnesis/submissions` | `[x]` | — | Era um bug de número errado: a aba mostrava "Respostas Recebidas (N)" com N cortado em 50 pelo `limit`. Teste novo `TestSubmissionsPagination`; `pytest` e `ruff` limpos. Fotos e movimentações **não** entram: fotos é galeria de uma paciente só (limitada) e `movements/recent` é "recentes" por definição (limit 50) |
| `PG-05` | Tela de anamneses usa `Pagination` (10 por página) e o contador usa `total_count` | `[x]` | PG-01, PG-04 | `tsc` e testes do front passam; clicado: aba mostra 92 (= `count(*)` no Postgres), "Página 2 de 10" |
| `PG-06` | Tela de venda: picker de paciente por busca (não `<select>`), itens em cartões, resumo, CSS Module | `[x]` | — | As classes `sale-form__*` não tinham CSS, por isso a tela parecia quebrada. `<select>` com 50 pacientes não é usável; busca mostra 5 por vez |
| `PG-07` | `useProcedures()` lia só 200; select de venda cortava o catálogo em silêncio | `[x]` | — | Agora lê todas as páginas. `usePatients` (50) não foi mexido: o picker é por busca e mostra 5 por vez, não há select a cortar. Sem teste automatizado do hook de procedimentos |
| `PG-08` | Página na URL (`?page=2`) em pacientes, procedimentos, ranking (`?ranking=`) e fichas (`?fichas=`) | `[x]` | PG-01 | Hook `usePageParam` com 4 testes: `?page=3` não reseta na montagem, valor inválido cai na 1, filtro novo volta à 1. Só a página vai à URL; filtros seguem em estado local. Falta clicar com a API real |
| `PG-09` | Layout das telas Financeiro e Despesas Fixas | `[x]` | — | `fieldset.form__field` virava linha de chips para qualquer fieldset (texto, inputs e selects se espalhavam); agora só em grupos de rádios. Despesas Fixas não tinha CSS (classes `fixed-expenses__*`): criado `FixedExpenses.module.css` e paginação no cliente (10/pág.; o banco de dev tem 346 ativas, dado de carga). Conferido por captura no Chrome |
| `PG-10` | Varredura de 19 rotas (desktop 1280px e celular 390px): paginar `/retornos` (10/pág.) e abas Aniversariantes/Retornos do Disparos WhatsApp (12/pág.); reengajamento 20→10/pág. | `[x]` | PG-01 | `/retornos` tinha 19.205 px de altura (58 cards sem paginação). Paginação no cliente: a lista completa continua alimentando os contadores (58 "para chamar") |
| `PG-11` | Correções de layout achadas na varredura | `[x]` | — | Simulador: campos colados (sem gap); form de paciente: checkbox de WhatsApp sem CSS; celular: nome longo de paciente, ações da pergunta de anamnese e `<select>` do insumo no procedimento causavam rolagem horizontal. Conferido por captura e por medição de `scrollWidth` |
| `PG-12` | Aba "Clientes Inativas" paginada no servidor (10/pág., página na URL); `ProcedureForm` sem `Number`/`toFixed` em dinheiro | `[x]` | — | A aba mostrava "(2982)" no título mas só 50 cards. Agora 2.982 = 504 inativas + 2.478 nunca tratadas, e "Página 1 de 248" (2.478 ÷ 10). Dinheiro da ficha técnica agora em Decimal via `mulFractionalQty`/`percentOf` (novos, 3 testes): 3 × R$ 450,00 = R$ 1.350,00 conferido no Chrome. `Pagination` ganhou `showTotal` para páginas com duas listas |

**Fora do escopo, não corrigido:** card "Meta de Faturamento Mensal" do dashboard com dois botões "Definir Meta"; `z.string().refine(Number(v) > 0)` nos schemas de preço (só comparação, não é cálculo).
