"""B-02: cadastro público de uma clínica nova, numa transação.

Cria clínica, usuária administradora, profissional (tenant) e o registro
do aceite dos termos. A assinatura em teste não é criada aqui: o
BillingService a cria na primeira consulta, contando os dias de teste a
partir de `clinic.created_at`; financial_settings também nasce sob
demanda (`get_or_create_default`). Assim o teste começa sem pagamento e
sem cartão.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.phone import InvalidPhoneError, normalize_br_phone
from app.core.slug import generate_slug
from app.core.supabase_admin import SupabaseAdminClient, SupabaseAdminError
from app.models.clinic import Clinic
from app.models.professional import Professional
from app.models.user import User
from app.repositories.terms_acceptance import TermsAcceptanceRepository
from app.repositories.user import UserRepository
from app.schemas.user import CURRENT_TERMS_VERSION

logger = logging.getLogger(__name__)

# Papel de quem contrata: administra a própria clínica (require_admin).
OWNER_ROLE = "admin"


class SignupError(Exception):
    """Falha ao falar com o Supabase Auth por um motivo que não é
    "e-mail já existe" (ex.: serviço fora). A rota devolve 502."""


@dataclass(frozen=True)
class SignupResult:
    email: str
    # False quando o e-mail já tinha conta: nada foi criado. A rota
    # responde igual nos dois casos, para não revelar quem é cliente.
    created: bool
    user_id: UUID | None = None


class SignupService:
    def __init__(
        self,
        user_repo: UserRepository,
        session: Session,
        supabase_admin: SupabaseAdminClient | None = None,
        terms_repo: TermsAcceptanceRepository | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._session = session
        # Injetável para teste; só instanciado na hora de convidar, para
        # não exigir SUPABASE_SERVICE_ROLE_KEY só para montar o serviço.
        self._supabase_admin = supabase_admin
        self._terms_repo = terms_repo or TermsAcceptanceRepository(session)

    def signup(
        self,
        name: str,
        clinic_name: str,
        email: str,
        phone: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
        attribution: dict[str, str] | None = None,
    ) -> SignupResult:
        normalized_email = email.lower().strip()
        try:
            normalized_phone = normalize_br_phone(phone)
        except InvalidPhoneError as exc:
            raise ValueError("WhatsApp inválido. Use DDD + número.") from exc

        # Idempotência: um duplo clique manda dois pedidos ao mesmo tempo.
        # O lock por e-mail (liberado no fim da transação) faz o segundo
        # esperar o primeiro gravar; aí ele acha o e-mail e não cria nada.
        # Sem isso, o convite do segundo devolveria o MESMO id do Supabase
        # (invite_or_find_user recupera o id em HTTP 422), a gravação
        # falharia por chave duplicada e o desfazer apagaria a conta recém
        # criada pelo primeiro pedido.
        self._lock_email(normalized_email)
        if self._user_repo.get_by_email(normalized_email) is not None:
            return SignupResult(email=normalized_email, created=False)

        admin = self._supabase_admin or SupabaseAdminClient()
        try:
            user_id, existed_in_auth = admin.invite_or_find_user(
                normalized_email, redirect_to=settings.FRONTEND_URL
            )
        except SupabaseAdminError as exc:
            raise SignupError(str(exc)) from exc

        # O id pode ser de uma conta que já existia no Supabase (HTTP 422).
        # Se ela já tem usuário aqui com outro e-mail, não mexe em nada.
        if self._user_repo.get_by_id(user_id) is not None:
            logger.warning("signup: id do Supabase já vinculado a outro usuário")
            return SignupResult(email=normalized_email, created=False)

        clean_name = " ".join(name.split())
        try:
            clinic = Clinic(
                id=uuid4(),
                name=" ".join(clinic_name.split()),
                phone=normalized_phone,
                email=normalized_email,
                plan="standard",
                is_active=True,
                # Só as chaves preenchidas; sem nenhuma, fica NULL.
                signup_attribution={k: v for k, v in (attribution or {}).items() if v} or None,
            )
            self._session.add(clinic)
            self._session.flush()

            user = User(
                id=user_id,
                clinic_id=clinic.id,
                name=clean_name,
                email=normalized_email,
                role=OWNER_ROLE,
                is_superuser=False,
                is_active=True,
            )
            self._user_repo.add(user)
            self._session.flush()

            self._session.add(
                Professional(
                    id=user_id,
                    clinic_id=clinic.id,
                    user_id=user_id,
                    name=clean_name,
                    slug=generate_slug(clean_name, user_id),
                    timezone=settings.DEFAULT_TIMEZONE,
                    is_active=True,
                )
            )
            self._session.flush()

            # Aceite dos termos (G-10): a tela de cadastro exige a caixa
            # marcada, então a conta já nasce com o aceite registrado.
            user.terms_version = CURRENT_TERMS_VERSION
            user.terms_accepted_at = datetime.now(UTC)
            self._terms_repo.record_acceptance(
                user_id=user_id,
                terms_version=CURRENT_TERMS_VERSION,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self._session.flush()
        except Exception:
            # Mesmo cuidado do setup_root: sem as linhas locais, o login
            # dessa pessoa nunca resolveria um professional_id. Só apaga a
            # conta que este pedido criou; uma que já existia não é nossa.
            if not existed_in_auth:
                admin.delete_user(user_id)
            raise

        if existed_in_auth:
            # O e-mail já tinha conta no Supabase (sem usuário aqui): o
            # convite não sai nesse caso, então mandamos o e-mail de criar
            # senha. Sem isso a tela dizia "enviamos um link" e nada chegava.
            try:
                admin.send_password_recovery(
                    normalized_email, redirect_to=settings.FRONTEND_URL
                )
            except SupabaseAdminError as exc:
                # A conta já está criada; "Esqueceu a senha?" no login resolve.
                logger.error("signup: e-mail de senha não enviado: %s", exc)

        return SignupResult(email=normalized_email, created=True, user_id=user_id)

    def _lock_email(self, email: str) -> None:
        bind = self._session.get_bind()
        if bind.dialect.name != "postgresql":
            return  # testes unitários em SQLite: sem concorrência real
        self._session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:k))"),
            {"k": f"signup:{email}"},
        )
