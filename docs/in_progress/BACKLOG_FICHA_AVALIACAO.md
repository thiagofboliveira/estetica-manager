# Backlog — Ficha de avaliação (preenchida pela profissional na consulta)

**Data:** 2026-12-18
**Origem:** a mãe do Thiago (primeira cliente, esteticista) usa uma ficha de papel de avaliação física e plano de tratamento durante a consulta e pediu uma página para isso, com perguntas editáveis e um registro por cliente.
**Princípio de produto:** ajuda a **economizar tempo** (para de reescrever a mesma ficha em papel) e a **reter pacientes** (o plano de sessões e o home care ficam registrados, e dá para comparar a pele de uma consulta com a da seguinte).

## Decisões

| ID | Decisão | Porquê |
|---|---|---|
| `EV-D1` | Tabelas próprias (`evaluation_questions`, `evaluations`), em vez de um `kind` na anamnese | A anamnese é da **paciente** (link público, TCLE, alerta de risco, assinatura) e tem **um** template. A avaliação é da **profissional**, dentro do app, e há **uma por data** (histórico). Misturar obrigaria todo `if kind` do fluxo público a conviver com o fluxo novo |
| `EV-D2` | `answers` guarda cópia do enunciado (`section`, `title`, `field_type`) junto do valor | Editar ou apagar uma pergunta depois não pode reescrever avaliações antigas (mesma lógica do I3) |
| `EV-D3` | Editar avaliação antiga preserva respostas de perguntas hoje desativadas | Sem isso, abrir e salvar uma avaliação antiga apagaria dado clínico em silêncio |
| `EV-D4` | Ficha padrão semeada só quando a profissional não tem **nenhuma** pergunta (nem inativa) | Quem desativou tudo de propósito não vê a ficha padrão voltar |
| `EV-D6` | Anonimizar a paciente apaga as avaliações; exportar os dados da titular inclui as avaliações | Dado de saúde não pode sobreviver à anonimização (LGPD Art. 18 VI) e a portabilidade tem de ser completa. Achado no code review do PR #41 |
| `EV-D5` | Dado de saúde (LGPD): RLS ENABLE+FORCE, 404 e nunca 403, **fora do contexto do assistente de IA** | Melasma, rosácea e afins são dado sensível; vazar entre profissionais é evento de extinção |

## Fase 1 — Registro e histórico

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `EV-01` | Migration `0066`: `evaluation_questions` e `evaluations` com RLS | `[x]` | — | Rodou `downgrade 0065` e `upgrade head` do zero; teste de arquitetura de RLS passa. Evidência: `pytest` 962 passed |
| `EV-02` | API: ficha editável (`/evaluations/form`, `/questions`), avaliação por paciente e data (`/evaluations`, `/evaluations/patient/{id}`) | `[x]` | EV-01 | 13 testes em `tests/test_evaluations.py`, incluindo isolamento real entre profissionais no Postgres |
| `EV-03` | Ficha padrão a partir da ficha de papel (seções 4 e 5) | `[x]` | EV-02 | Fototipo, biotipo, hidratação, elasticidade, discromias, outras alterações, observações, procedimentos propostos, nº de sessões, home care, restrições. **As seções 1 a 3 do papel ainda não foram enviadas** |
| `EV-04` | Tela do paciente: aba "Avaliações" com histórico por data | `[x]` | EV-02 | É onde a profissional já olha a cliente. Evidência: Aba “Avaliações” no paciente testada no navegador contra a API real: histórico por data, nova, editar |
| `EV-05` | Tela de preenchimento mobile (uma mão, em pé), com edição | `[x]` | EV-02 | Ela atende em pé, no celular: inputs 16px, alvos ≥ 48px. Evidência: Preenchimento testado em viewport 390px contra a API real (chips de 48px, inputs 16px). O teste achou e corrigiu um layout quebrado no editor da ficha |
| `EV-06` | Tela de editar a ficha (perguntas, opções, ordem, desativar) | `[x]` | EV-02 | É o pedido explícito da cliente: "permitir a edição de perguntas". Evidência: Criar pergunta em seção nova testado no navegador contra a API real; reordenar, desativar e excluir cobertos pela API |

## Fase 2 — Depois de provar uso

| ID | Task | Status | Depende | Nota |
|---|---|:--:|---|---|
| `EV-10` | Seções 1 a 3 da ficha de papel na ficha padrão | `[ ]` | foto da ficha completa | Hoje a ficha padrão cobre só o que apareceu na foto |
| `EV-11` | Assinatura da cliente e declaração de consentimento | `[-]` | EV-05 | Está no papel, mas hoje a anamnese já coleta TCLE assinado; decidir se duplicar vale a pena |
| `EV-12` | Exportar a avaliação em PDF para entregar à cliente | `[-]` | EV-05 | Reaproveitar `anamnesis/exportPdf.ts` |
| `EV-13` | "Transformar em pacote": do plano de sessões para uma venda de pacote | `[-]` | EV-05 | Liga a avaliação a dinheiro (reter e vender mais), mas exige decidir preço/sessões; só depois de a Fase 1 estar em uso |
