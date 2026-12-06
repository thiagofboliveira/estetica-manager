# Fábrica de software — 3 cargos + automação

**Data:** 2026-12-06 · **Tamanho:** mudança pequena (1 agente novo, ajustes em skills, CLAUDE.md e CI)

## Intenção

Organizar o trabalho com o Claude no Estética Manager em cargos claros, otimizando **assertividade, produtividade, uso de tokens e segurança**. O ganho real buscado é um só: **revisão independente antes de dar algo como pronto** — quem revisa não é quem escreveu.

## Objetivos

- Toda mudança de código passa por um revisor isolado, que não edita, antes do commit.
- Segurança revisada com checklist **deste domínio** (multi-tenant, LGPD de dados de saúde), não genérico.
- O que é verificável por máquina roda no CI (zero token), não num agente.

## Não-objetivos

- Separar PO e PM — `po-escopo` já cobre os dois.
- Agente de DevOps — Docker/Alembic/deploy viram seção nas skills de DEV; checagens viram CI.
- Skill orquestradora (`fabrica`) — o fluxo cabe numa tabela no CLAUDE.md.

## Anti-objetivos (falharia mesmo funcionando)

- Revisor que carimba "aprovado" sem rodar nada.
- Revisor que corrige código (perde a independência e mistura papéis).
- Subagent disparado para mudança só de texto/docs (token gasto sem risco a cobrir).

## Abordagens consideradas

| Abordagem | Trade-off | Decisão |
|---|---|---|
| 6 cargos + skill `fabrica` orquestrando gates por risco | 3–4 subagents por feature; 6 artefatos para manter | Descartada: custo alto para projeto solo |
| Cargos avulsos sem orquestração | Leve, mas depende de lembrar de chamar QA/segurança | Descartada: é exatamente o que escapa |
| **3 cargos + CI** (Produto, DEV, Revisor) | 1 subagent por mudança; segurança profunda sob demanda | **Escolhida pelo usuário** |

## Design

### Cargos

| Cargo | Forma | Muda? |
|---|---|---|
| Produto (PO+PM) | skill `po-escopo` | Não |
| DEV | skills `dev-backend`, `dev-frontend` | Ganham seção "Antes de dizer pronto" (chamar o Revisor) e, em `dev-backend`, notas operacionais (Docker :5434, Alembic, `.env`) |
| Revisor (QA+CYBERSEC) | subagent `.claude/agents/revisor.md` | **Novo** |

### Revisor

- **Ferramentas:** Read, Grep, Glob, Bash. Sem Edit/Write.
- **Entrada:** o diff (`git diff` do working tree ou `main...HEAD`) e, se houver, o doc da task em `docs/in_progress/`. Lê o diff e o que ele toca — não o repo inteiro.
- **Saída:** veredito `APROVADO` / `REPROVADO`, achados ordenados por gravidade, cada um com `arquivo:linha`, o problema e a evidência (comando rodado + saída). Não corrige.
- **Checklist:**
  1. *Evidência de DONE* — roda os testes afetados (`pytest -q -k …`, `tsc -b`, lint). Sem saída de comando, não há aprovação.
  2. *Invariantes I1–I7* do CLAUDE.md, aplicadas ao diff.
  3. *Segurança do domínio:*
     - `professional_id` só do JWT (I2); nenhuma rota aceita do body/query.
     - Tabela nova tem política **RLS** na migration (padrão de `0016_platform_tables_rls.py`).
     - Endpoints públicos (`public_agenda`, `public_anamnesis`): validação de entrada, limites, não enumeráveis.
     - LGPD: anamnese, fotos e dados de paciente não vão para log, erro ou resposta além do necessário.
     - Injeção: SQL cru, CSV (fórmula), HTML.
     - Segredo no diff.
- **Modelo:** `sonnet` — *decisão minha*: checklist fechado não precisa do modelo mais caro. Trocar para `inherit` se ele deixar passar algo.

### Quando chamar (regra no CLAUDE.md)

| Mudança | Fluxo |
|---|---|
| Só docs/texto | nenhum revisor |
| Fix ou feature comum | DEV → Revisor → commit |
| Toca auth, dinheiro, dados de paciente, endpoint público ou migration | DEV → Revisor + `/security-review` → commit |
| Demanda nova / escopo | Produto antes de tudo |

Revisor reprovou → DEV corrige → Revisor de novo (máximo 2 rodadas; depois, levar ao usuário).

### CI (`.github/workflows/ci.yml`)

- `alembic check` após `upgrade head` — falha se os models divergirem das migrations.
- `pip-audit` (adicionar ao extra `dev`) e `npm audit --audit-level=high` — vulnerabilidade em dependência bloqueia.

## Deixado para quem implementar

- Redação exata do prompt do Revisor e das seções nas skills.
- Se `npm audit` trouxer ruído herdado no primeiro run, registrar exceções explícitas em vez de afrouxar o nível.
