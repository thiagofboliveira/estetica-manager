import time

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text

from app.api.deps import require_active_subscription, require_feature
from app.api.v1 import (
    ai,
    anamnesis,
    assistant,
    billing,
    bookings,
    campaigns,
    cash,
    dashboard,
    evaluations,
    export,
    financial_settings,
    fixed_expenses,
    loyalty,
    patient_photos,
    patients,
    payment_fee_rules,
    plan_features,
    procedures,
    public_agenda,
    public_anamnesis,
    public_confirmation,
    push,
    reports,
    retention,
    sales,
    schedule,
    sessions,
    signup,
    super_admin,
    super_admin_plans,
    supplies,
    system,
    users,
    variable_expenses,
    vials,
    weekly_summary,
)
from app.core.body_limit import BodyLimitMiddleware
from app.core.config import settings
from app.core.impersonation_actions import audit_impersonated_writes
from app.db.session import unsafe_session_without_tenant
from app.domain.billing.plan_features import STOCK
from app.repositories.user import UserRepository

# G-08: Observabilidade e telemetria de erros via Sentry em produção.
# Se SENTRY_DSN não for informado, a telemetria não é inicializada (fail-safe).
if settings.SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENV,
        traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
        send_default_pii=False,  # LGPD: nunca coletar dados pessoais de pacientes/usuárias
        integrations=[
            FastApiIntegration(),
            SqlalchemyIntegration(),
        ],
    )

app = FastAPI(title="Estetica API", version="0.1.0")

# REV-05: rotas sem login não aceitam corpo arbitrariamente grande.
app.add_middleware(
    BodyLimitMiddleware,
    max_bytes=2 * 1024 * 1024,
    path_prefixes=("/api/v1/public", "/api/v1/billing/webhooks"),
)

# RS-02: ações que mudam dado sob "Entrar como" ficam auditadas.
app.middleware("http")(audit_impersonated_writes)

# B-04: sem isto, front e back em domínios diferentes (o cenário normal
# de deploy — ex. Vercel + Railway) têm toda chamada bloqueada pelo
# browser, mesmo com o backend respondendo certo. allow_origins nunca é
# "*" — nem em dev (localhost fixo) nem em produção (lista explícita via
# ALLOWED_ORIGINS). Uma lista vazia em produção é configuração
# incompleta, não motivo para abrir para qualquer origem.
if settings.ENV == "development":
    _cors_origins = ["http://localhost:5173"]
else:
    _cors_origins = settings.allowed_origins_list

if _cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Rota pública — não declara DbSession, então não passa pela
    validação de JWT nem exige tenant.

    G-06: antes respondia "ok" mesmo com o Postgres caído (não tocava o
    banco) — o Railway (railway.json healthcheckPath) nunca detectaria
    e nunca reiniciaria o container. Um SELECT 1 trivial (sem tenant,
    sem dado de negócio) prova que a conexão real está de pé; falha aqui
    vira 503, que o orquestrador entende como "não saudável"."""
    try:
        with unsafe_session_without_tenant("healthcheck") as session:
            session.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(
            status_code=503, detail="Banco de dados indisponível"
        ) from None
    return {"status": "ok"}


class DevLoginPayload(BaseModel):
    email: str | None = None
    password: str | None = None


if settings.ENV == "development":
    # S-01b: sem fallback hardcoded — ver core/security.py._decode_dev().
    if not settings.DEV_AUTH_SECRET:
        raise RuntimeError(
            "ENV=development exige DEV_AUTH_SECRET no .env "
            "(sem default: um segredo hardcoded que assina token de superadmin é público)"
        )
    dev_secret = settings.DEV_AUTH_SECRET

    @app.post("/dev/login", tags=["dev"])
    def dev_login(payload: DevLoginPayload | None = None) -> dict[str, str]:
        """SOMENTE dev local sem Supabase (ver core/security.py)."""
        now = int(time.time())
        user_id = "00000000-0000-0000-0000-000000000001"

        with unsafe_session_without_tenant("dev_login authentication") as db_sess:
            user_repo = UserRepository(db_sess)
            target_user = None
            if payload and payload.email:
                target_user = user_repo.get_by_email(payload.email.strip().lower())
            if not target_user:
                users = user_repo.list_all()
                if users:
                    target_user = users[0]
            if target_user:
                user_id = str(target_user.id)

        token = jwt.encode(
            {
                "sub": user_id,
                "aud": settings.SUPABASE_JWT_AUDIENCE,
                "role": settings.SUPABASE_JWT_AUDIENCE,
                "iat": now,
                "exp": now + 3600 * 24,
            },
            dev_secret,
            algorithm="HS256",
        )
        return {"access_token": token}

    from uuid import UUID as _UUID

    from fastapi import Depends as _Depends
    from fastapi.security import HTTPAuthorizationCredentials as _HTTPCreds
    from fastapi.security import HTTPBearer as _HTTPBearer

    @app.post("/dev/impersonate/{user_id}", tags=["dev"])
    def dev_impersonate(
        user_id: str,
        creds: _HTTPCreds = _Depends(_HTTPBearer()),
    ) -> dict[str, str]:
        """Gera um token de impersonação para um usuário específico.
        Exige que o chamador seja um Super Admin autenticado.
        SOMENTE disponível em ENV=development.
        """
        from fastapi import HTTPException as _HTTPEx
        from fastapi import status as _status

        from app.core.security import _decode as _sec_decode
        from app.db.session import unsafe_session_without_tenant as _unsafe_sess

        # Valida que quem chama é superadmin
        claims = _sec_decode(creds.credentials)
        caller_id = claims.get("sub")

        with _unsafe_sess("dev_impersonate auth check") as db_sess:
            caller_repo = UserRepository(db_sess)
            caller = caller_repo.get_by_id(_UUID(caller_id))
            if not caller or (caller.role != "superadmin" and not caller.is_superuser):
                raise _HTTPEx(
                    status_code=_status.HTTP_403_FORBIDDEN,
                    detail="Apenas Super Admin pode impersonar usuários",
                )

            target = caller_repo.get_by_id(_UUID(user_id))
            if not target:
                raise _HTTPEx(
                    status_code=_status.HTTP_404_NOT_FOUND,
                    detail="Usuário não encontrado",
                )

        now = int(time.time())
        token = jwt.encode(
            {
                "sub": user_id,
                "aud": settings.SUPABASE_JWT_AUDIENCE,
                "role": settings.SUPABASE_JWT_AUDIENCE,
                "iat": now,
                "exp": now + 3600 * 8,
                "impersonated_by": caller_id,
            },
            dev_secret,
            algorithm="HS256",
        )
        return {"access_token": token}


_PAID = [Depends(require_active_subscription)]

app.include_router(
    patients.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(procedures.public_router, prefix="/api/v1")
app.include_router(
    procedures.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(financial_settings.router, prefix="/api/v1")
app.include_router(payment_fee_rules.router, prefix="/api/v1")
app.include_router(
    sales.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(
    sessions.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(
    bookings.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(
    ai.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(
    retention.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(fixed_expenses.router, prefix="/api/v1")
app.include_router(
    dashboard.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(
    reports.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(
    export.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(system.router, prefix="/api/v1")
app.include_router(signup.router, prefix="/api/v1")
app.include_router(push.router, prefix="/api/v1")
app.include_router(schedule.router, prefix="/api/v1", dependencies=_PAID)
app.include_router(cash.router, prefix="/api/v1", dependencies=_PAID)
app.include_router(variable_expenses.router, prefix="/api/v1", dependencies=_PAID)
app.include_router(users.router, prefix="/api/v1")
app.include_router(super_admin.router, prefix="/api/v1")
app.include_router(super_admin_plans.router, prefix="/api/v1")
app.include_router(plan_features.router, prefix="/api/v1")
app.include_router(public_agenda.router, prefix="/api/v1")
app.include_router(public_confirmation.router, prefix="/api/v1")
app.include_router(weekly_summary.router, prefix="/api/v1")
app.include_router(
    anamnesis.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(public_anamnesis.router, prefix="/api/v1")
app.include_router(evaluations.router, prefix="/api/v1", dependencies=_PAID)
app.include_router(
    patient_photos.router, prefix="/api/v1", dependencies=_PAID
)
# Estoque só para planos que o liberam (tela de Planos do Super Admin).
_STOCK = [*_PAID, Depends(require_feature(STOCK))]
app.include_router(
    vials.router, prefix="/api/v1", dependencies=_STOCK
)
app.include_router(
    supplies.router, prefix="/api/v1", dependencies=_STOCK
)
app.include_router(billing.router, prefix="/api/v1")
app.include_router(
    campaigns.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(
    assistant.router, prefix="/api/v1", dependencies=_PAID
)
app.include_router(loyalty.router, prefix="/api/v1")

