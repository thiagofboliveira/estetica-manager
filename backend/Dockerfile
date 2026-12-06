FROM python:3.12-slim AS builder

# G-02: estágio de build isolado — gcc/libpq-dev só existem aqui
# (necessários para compilar psycopg2 e afins), nunca no layer final que
# roda em produção. Reduz a imagem e a superfície de ataque.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/pyproject.toml /app/
RUN pip install --no-cache-dir --prefix=/install .


FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    ENV=production \
    FORWARDED_ALLOW_IPS="*"
# FORWARDED_ALLOW_IPS: atrás do proxy do Railway, sem isto request.client.host
# é o IP do proxy e o rate limit por IP vira um limite global.

# libpq5 (runtime da lib C usada por psycopg2) sem o -dev/gcc do build.
# curl mantido: usado pelo healthcheck de plataforma (Railway).
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system app && useradd --system --gid app --home-dir /app app

WORKDIR /app
COPY --from=builder /install /usr/local

COPY backend/alembic.ini /app/
COPY backend/alembic /app/alembic
COPY backend/app /app/app

# G-02: non-root — um processo comprometido não ganha privilégio de
# root no container à toa.
RUN chown -R app:app /app
USER app

EXPOSE 8000

# REV-12: migração roda aqui só quando RUN_MIGRATIONS=1 (default, p/ hosts sem
# etapa de release). Com mais de uma réplica, defina RUN_MIGRATIONS=0 e rode
# `alembic upgrade head` numa etapa de release (railway.json: preDeployCommand),
# senão duas réplicas migram ao mesmo tempo.
# REV-04: --proxy-headers lê X-Forwarded-For para o IP real do visitante (rate
# limit por IP). Defina FORWARDED_ALLOW_IPS com o IP do proxy — nunca "*".
CMD ["sh", "-c", "if [ \"${RUN_MIGRATIONS:-1}\" = \"1\" ]; then alembic upgrade head || exit 1; fi; exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
