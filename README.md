# Estética Manager (Lumina)

Micro-SaaS de **gestão financeira e retenção** para esteticistas autônomas: mostra o lucro real de cada procedimento e lembra quem chamar de volta.

**Stack:** FastAPI + SQLAlchemy 2.0 + PostgreSQL (RLS) no backend · React + TypeScript + Vite no frontend.

## Rodando localmente

```bash
docker compose -f docker-compose.dev.yml up -d          # Postgres :5434
cd backend && .venv/bin/alembic upgrade head
cd backend && .venv/bin/python -m uvicorn app.main:app --port 8010 --reload
cd frontend && npm run dev                              # :5173
```

Detalhes (variáveis de ambiente, conta de teste, verificação): [CLAUDE.md](CLAUDE.md).

## Mapa do repositório

| Caminho | O quê |
|---|---|
| `backend/` | API (`app/`), migrations (`alembic/`), testes (`tests/`) |
| `frontend/` | SPA React (`src/`); scripts auxiliares em `frontend/scripts/` |
| `docs/` | Documentação por estado (`finished/`, `in_progress/`, `pending/`), produto, guias — ver [docs/README.md](docs/README.md) |
| `scripts/backup/` | Backup e restore do Postgres (com verificação) |
| [ENGENHARIA.md](ENGENHARIA.md) | As sete invariantes do sistema |
| [CLAUDE.md](CLAUDE.md) | Guia de trabalho (convenções, verificação, commits) |

## Deploy: o que o cadastro público precisa

O `/cadastro` (`POST /api/v1/public/signup`) só funciona em produção com:

| Variável | Por quê |
|---|---|
| `SUPABASE_SERVICE_ROLE_KEY` | Cria a conta e manda o convite. Sem ela, todo cadastro dá 502 |
| `FRONTEND_URL` | Para onde o link do convite leva (deve ser o domínio do site) |
| `FORWARDED_ALLOW_IPS` | O limite de 5 cadastros/hora é por IP do visitante, lido do `X-Forwarded-For`. Sem a variável, todo mundo aparece com o IP do proxy e o limite vira **global** (o 6º cadastro da hora é recusado). O `Dockerfile` define `*`, que resolve isso, mas aí o uvicorn confia no **primeiro** IP da lista, que o próprio visitante pode escrever: um script contorna o limite trocando o cabeçalho. Com o IP/faixa do proxy da plataforma no lugar de `*`, os dois problemas somem |

Depois de cada deploy que mexa nisso: faça um cadastro com um e-mail seu e confira se o convite chega e se a senha é criada.
