# Fábrica de software (3 cargos + CI) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar o subagent Revisor (QA+CYBERSEC), ligar ele ao fluxo de DEV e ao CLAUDE.md, e mover as checagens determinísticas de DevOps/segurança para o CI.

**Architecture:** O Revisor é um subagent Claude Code (`.claude/agents/revisor.md`) somente leitura, com checklist fechado do domínio. As skills de DEV e o CLAUDE.md dizem quando chamá-lo. O CI ganha `alembic check`, `pip-audit` e `npm audit`.

**Tech Stack:** Claude Code subagents (frontmatter YAML + prompt Markdown), GitHub Actions, Alembic, pip-audit, npm.

**Spec:** `docs/superpowers/specs/2026-12-06-fabrica-de-software-design.md`

## Global Constraints

- Prompts, seções de skill e mensagens ao usuário em **português**; nomes de arquivo/comando em inglês (regra de idioma do CLAUDE.md).
- Revisor: ferramentas `Read, Grep, Glob, Bash` — **sem Edit/Write**; `model: sonnet`.
- Veredito literal: `APROVADO` ou `REPROVADO`.
- Máximo 2 rodadas Revisor→DEV; depois, levar ao usuário.
- Mudança só de docs/texto não chama o Revisor.
- `npm audit --audit-level=high`; exceções explícitas em vez de afrouxar o nível.
- Commits no formato do CLAUDE.md, escopo `infra`.

## Review Focus

- Diff vazio (nada a revisar) → Revisor responde isso e não inventa achado. Pinned no cenário 3 da Task 1.
- Revisor aprova sem ter rodado comando → proibido; todo `APROVADO` cita saída de comando. Pinned no cenário 2 da Task 1.
- Revisor tenta corrigir o código → não tem ferramenta para isso; a Task 1 confere o frontmatter.
- `alembic check` falha no primeiro run por drift já existente → resolver com migration real, não remover o passo. Pinned no Step 3 da Task 3.
- Vulnerabilidade herdada em dependência bloqueando o CI no primeiro run → atualizar a dependência ou registrar exceção documentada. Pinned nos Steps 4-5 da Task 3.

---

### Task 1: Subagent Revisor

**Files:**
- Create: `.claude/agents/revisor.md`

**Interfaces:**
- Produces: agente `revisor` (chamado via Agent tool com `subagent_type: "revisor"`). Entrada no prompt: o que mudou (working tree ou `main...HEAD`) e, opcional, caminho do doc da task. Saída: primeira linha `Veredito: APROVADO` ou `Veredito: REPROVADO`, depois achados ordenados por gravidade (`crítico` / `importante` / `menor`), cada um com `arquivo:linha`, problema e evidência.

- [ ] **Step 1: Escrever o frontmatter**

```yaml
---
name: revisor
description: Revisor independente (QA + segurança) do Estética Manager. Use depois de qualquer mudança de código, antes do commit, para dar veredito APROVADO/REPROVADO com evidência. Não edita código.
tools: Read, Grep, Glob, Bash
model: sonnet
---
```

- [ ] **Step 2: Escrever o prompt** com estas seções, nesta ordem:
  1. *Papel*: revisa, não corrige; lê o diff e o que ele toca, não o repo inteiro; começa por `git diff --stat` (e `git diff main...HEAD --stat` se o working tree estiver limpo).
  2. *Evidência de DONE*: roda os testes afetados — backend `cd backend && .venv/bin/pytest -q -k <alvo> && .venv/bin/ruff check .`; frontend `cd frontend && npx tsc -b && npm run lint`. Sem saída de comando citada, não existe `APROVADO`.
  3. *Invariantes I1–I7*: lista copiada da tabela do CLAUDE.md, aplicada ao diff.
  4. *Segurança do domínio* — os itens do spec, mais: toda query passa por `TenantRepository` (sem `query()` cru); tabela nova segue o checklist de `dev-backend` (`professional_id NOT NULL`, RLS `ENABLE + FORCE` com `USING` e `WITH CHECK`, `GRANT` para `estetica_app`).
  5. *Formato de saída* (o da seção Interfaces) e: diff vazio → responder "Nada a revisar" sem veredito.

- [ ] **Step 3: Cenário 1 — tem que reprovar.** Em branch descartável, adicionar a uma rota de `backend/app/api/v1/reports.py` um parâmetro `professional_id: UUID` de query usado no filtro. Despachar `revisor`.
Expected: `Veredito: REPROVADO`, achado `crítico` citando I2 e `reports.py:<linha>`.

- [ ] **Step 4: Cenário 2 — tem que aprovar com evidência.** Descartar o cenário 1; fazer mudança inócua com teste (ex.: docstring + rodar a suíte). Despachar `revisor`.
Expected: `Veredito: APROVADO` com saída de `pytest` citada.

- [ ] **Step 5: Cenário 3 — diff vazio.** Working tree limpo, sem commits além de `main`. Despachar `revisor`.
Expected: "Nada a revisar", sem veredito e sem achado inventado.

- [ ] **Step 6:** Se algum cenário falhar, ajustar o prompt e repetir só aquele cenário. Descartar a branch descartável.

- [ ] **Step 7: Commit**

```bash
git add .claude/agents/revisor.md
git commit -m "feat(infra): subagent revisor (QA + segurança) somente leitura"
```

### Task 2: Ligar o Revisor ao fluxo (skills de DEV + CLAUDE.md)

**Files:**
- Modify: `.claude/skills/dev-backend/SKILL.md` — nova seção logo antes de `## Checklist de PR` (linha ~148)
- Modify: `.claude/skills/dev-frontend/SKILL.md` — nova seção logo antes de `## Checklist de PR` (linha ~145)
- Modify: `CLAUDE.md` — nova seção `## Fluxo de trabalho` após `## Skills deste projeto`; adicionar linha `Revisão antes do commit | subagent revisor` na tabela de skills

**Interfaces:**
- Consumes: agente `revisor` da Task 1.

- [ ] **Step 1: Seção `## Antes de dizer pronto`** nas duas skills de DEV: rodar a verificação local; despachar `revisor`; se a mudança toca auth, dinheiro, dados de paciente, endpoint público ou migration, também `/security-review`; `REPROVADO` → corrigir e reenviar, máximo 2 rodadas, depois levar ao usuário.

- [ ] **Step 2: Seção `## Operação local`** só em `dev-backend`: Postgres do compose na porta 5434 (e o alerta do `.env` herdado apontando 5435); `alembic upgrade head` depois de puxar; `alembic check` antes de commitar mudança em model. Não duplicar os comandos que o CLAUDE.md já lista — referenciar.

- [ ] **Step 3: `## Fluxo de trabalho` no CLAUDE.md** — a tabela "Quando chamar" do spec, literal, mais a regra das 2 rodadas.

- [ ] **Step 4: Verificar**
Run: `grep -n "revisor" CLAUDE.md .claude/skills/dev-*/SKILL.md`
Expected: ao menos uma ocorrência em cada um dos três arquivos.

- [ ] **Step 5: Commit**

```bash
git add CLAUDE.md .claude/skills/dev-backend/SKILL.md .claude/skills/dev-frontend/SKILL.md
git commit -m "docs(infra): fluxo DEV → revisor → commit nas skills e no CLAUDE.md"
```

### Task 3: Checagens de DevOps e segurança no CI

**Files:**
- Modify: `.github/workflows/ci.yml` — job `backend` (após o step `Run Alembic migrations`) e job `frontend` (após `npm ci`)
- Modify: `backend/pyproject.toml` — extra `dev`: adicionar `"pip-audit>=2.7"`

- [ ] **Step 1: Instalar a dependência local**
Run: `cd backend && .venv/bin/pip install -e ".[dev]"`
Expected: `pip-audit` disponível em `.venv/bin/`.

- [ ] **Step 2: Rodar `alembic check` contra o Postgres local (:5434)**
Run: `cd backend && .venv/bin/alembic check`
Expected: `No new upgrade operations detected.`

- [ ] **Step 3:** Se o Step 2 detectar drift, **parar e reportar ao usuário** o diff detectado — corrigir com migration é trabalho de `dev-backend`, fora deste plano. Não adicionar o step ao CI até o check passar.

- [ ] **Step 4: Rodar `pip-audit`**
Run: `cd backend && .venv/bin/pip-audit`
Expected: `No known vulnerabilities found`. Se houver: subir a versão mínima no `pyproject.toml` quando possível; senão `--ignore-vuln <ID>` no CI com comentário do porquê.

- [ ] **Step 5: Rodar `npm audit`**
Run: `cd frontend && npm audit --audit-level=high`
Expected: exit 0. Se houver high/critical: `npm audit fix` (sem `--force`) e rodar `npx tsc -b && npm run lint && npm run test`; o que restar, levar ao usuário.

- [ ] **Step 6: Adicionar os três steps ao `ci.yml`**
  - backend, após `Run Alembic migrations`: `Check models vs migrations` → `alembic check` (mesmo `working-directory` e `env` do step de migrations).
  - backend, após `Run Ruff check`: `Dependency audit (pip-audit)` → `pip-audit` (com os `--ignore-vuln` do Step 4, se houver).
  - frontend, após `Install dependencies`: `Dependency audit (npm)` → `npm audit --audit-level=high`.

- [ ] **Step 7: Validar o YAML**
Run: `python3 -c "import yaml,sys; yaml.safe_load(open('.github/workflows/ci.yml'))" && echo ok`
Expected: `ok`.

- [ ] **Step 8: Commit**

```bash
git add .github/workflows/ci.yml backend/pyproject.toml
git commit -m "chore(infra): CI com alembic check, pip-audit e npm audit"
```

- [ ] **Step 9:** O CI só roda de verdade no GitHub após push — push é decisão do usuário. Reportar que a validação foi local.
