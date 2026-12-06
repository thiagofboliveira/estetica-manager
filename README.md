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
| `scripts/windows/` | Atalhos PowerShell do ambiente Windows (caminhos fixos; legado) |
| [ENGENHARIA.md](ENGENHARIA.md) | As sete invariantes do sistema |
| [CLAUDE.md](CLAUDE.md) | Guia de trabalho (convenções, verificação, commits) |
