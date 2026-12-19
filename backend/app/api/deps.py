"""Dependency chain: JWT -> tenant -> sessão.

É impossível obter uma DbSession sem antes ter passado pela validação
do JWT — não existe caminho no código que produza sessão sem tenant.
Rotas públicas (/health) simplesmente não declaram DbSession.
"""

from datetime import timedelta
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import get_current_professional_id
from app.db.session import get_tenant_session, unsafe_session_without_tenant
from app.models.user import User
from app.repositories.ai_usage import AIUsageRepository
from app.repositories.anamnesis import (
    AnamnesisQuestionRepository,
    AnamnesisSubmissionRepository,
    AnamnesisTemplateRepository,
)
from app.repositories.booking import BookingRepository
from app.repositories.clinic import ClinicRepository
from app.repositories.evaluation import (
    EvaluationQuestionRepository,
    EvaluationRepository,
)
from app.repositories.event import EventRepository
from app.repositories.financial_settings import FinancialSettingsRepository
from app.repositories.fixed_expense import FixedExpenseRepository
from app.repositories.loyalty_repository import LoyaltyRepository
from app.repositories.patient import PatientRepository
from app.repositories.patient_photo_repository import PatientPhotoRepository
from app.repositories.payment_fee_rule import PaymentFeeRuleRepository
from app.repositories.procedure import ProcedureRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.return_opportunity import ReturnOpportunityRepository
from app.repositories.sale import SaleRepository
from app.repositories.sale_item import SaleItemRepository
from app.repositories.sale_payment import SalePaymentRepository
from app.repositories.schedule import ScheduleBlockRepository, WorkDayRepository
from app.repositories.session import SessionRepository
from app.repositories.supply_repository import SupplyRepository
from app.repositories.terms_acceptance import TermsAcceptanceRepository
from app.repositories.user import UserRepository
from app.repositories.vial_repository import OpenVialRepository
from app.services.agenda_service import AgendaService
from app.services.ai_providers import TextProvider, build_provider
from app.services.ai_text_service import AITextService
from app.services.anamnesis_service import AnamnesisService
from app.services.attribution_service import AttributionService
from app.services.booking_service import BookingService
from app.services.clinic_service import ClinicService
from app.services.dashboard_service import DashboardService
from app.services.evaluation_service import EvaluationService
from app.services.event_service import EventService
from app.services.expenses_by_category_service import ExpensesByCategoryService
from app.services.export_service import ExportService
from app.services.financial_settings_service import FinancialSettingsService
from app.services.fixed_expense_service import FixedExpenseService
from app.services.goal_suggestion_service import GoalSuggestionService
from app.services.patient_merge_service import PatientMergeService
from app.services.patient_photo_service import PatientPhotoService
from app.services.patient_service import PatientService
from app.services.patient_timeline_service import PatientTimelineService
from app.services.payment_fee_rule_service import PaymentFeeRuleService
from app.services.plan_service import PlanService
from app.services.procedure_ranking_service import ProcedureRankingService
from app.services.procedure_service import ProcedureService
from app.services.retention_service import RetentionService
from app.services.sale_service import SaleService
from app.services.session_service import SessionService
from app.services.signup_service import SignupService
from app.services.supply_service import SupplyService
from app.services.system_service import SystemService
from app.services.user_service import UserService
from app.services.vial_service import VialService
from app.services.weekly_summary_service import WeeklySummaryService

if TYPE_CHECKING:
    from app.services.assistant_service import AssistantService
    from app.services.billing_service import BillingService
    from app.services.campaign_service import CampaignService
    from app.services.loyalty_service import LoyaltyService

CurrentProfessional = Annotated[UUID, Depends(get_current_professional_id)]


_patient_import_rate_limiter = InMemoryRateLimiter(
    max_calls=3, window=timedelta(hours=1)
)


def check_patient_import_rate_limit(professional_id: CurrentProfessional) -> None:
    """3 chamadas/hora por profissional para POST /patients/import (AC-07)."""
    retry_after = _patient_import_rate_limiter.check(professional_id)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Limite de importações em lote excedido. Tente novamente em breve.",
            headers={"Retry-After": str(max(1, int(retry_after.total_seconds())))},
        )


PatientImportRateLimit = Annotated[None, Depends(check_patient_import_rate_limit)]


# S-04: rate limit por IP em rotas PÚBLICAS (sem professional_id — a
# rota é alcançada antes de qualquer JWT). /system/setup em particular:
# sem limite, um atacante poderia bombardear convites via Supabase Admin
# API (SUPABASE_SERVICE_ROLE_KEY) ou tentar exaurir o guard de
# count() > 0 de alguma forma. IP é heurística fraca (proxy/NAT
# compartilham IP, VPN troca), mas é a única chave disponível sem
# autenticação — suficiente para conter abuso casual, não um atacante
# dedicado (esse precisa de S-01/RLS, não de rate limit).
_system_setup_rate_limiter = InMemoryRateLimiter(max_calls=5, window=timedelta(hours=1))


def check_system_setup_rate_limit(request: Request) -> None:
    """5 chamadas/hora por IP para POST /system/setup."""
    client_ip = request.client.host if request.client else "unknown"
    retry_after = _system_setup_rate_limiter.check(client_ip)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de configuração. Tente novamente em breve.",
            headers={"Retry-After": str(max(1, int(retry_after.total_seconds())))},
        )


SystemSetupRateLimit = Annotated[None, Depends(check_system_setup_rate_limit)]


# S-04 / B-02: o cadastro público manda convite pela Admin API do Supabase.
# Sem limite, um script dispararia e-mails em nome do Lumina.
_signup_rate_limiter = InMemoryRateLimiter(max_calls=5, window=timedelta(hours=1))


def check_signup_rate_limit(request: Request) -> None:
    """5 cadastros/hora por IP para POST /public/signup."""
    client_ip = request.client.host if request.client else "unknown"
    retry_after = _signup_rate_limiter.check(client_ip)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de cadastro. Tente novamente em alguns minutos.",
            headers={"Retry-After": str(max(1, int(retry_after.total_seconds())))},
        )


SignupRateLimit = Annotated[None, Depends(check_signup_rate_limit)]


# REV-10: sem limite, qualquer usuário logado enumerava códigos de cupom.
_coupon_validate_rate_limiter = InMemoryRateLimiter(
    max_calls=30, window=timedelta(hours=1)
)


def check_coupon_validate_rate_limit(professional_id: CurrentProfessional) -> None:
    """30 validações de cupom/hora por profissional."""
    retry_after = _coupon_validate_rate_limiter.check(professional_id)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de cupom. Tente novamente em breve.",
            headers={"Retry-After": str(max(1, int(retry_after.total_seconds())))},
        )


CouponValidateRateLimit = Annotated[None, Depends(check_coupon_validate_rate_limit)]


def _db(professional_id: CurrentProfessional):
    yield from get_tenant_session(professional_id)


DbSession = Annotated[Session, Depends(_db)]


def _system_db():
    with unsafe_session_without_tenant("system status or setup") as session:
        yield session


SystemDbSession = Annotated[Session, Depends(_system_db)]


def get_current_user(session: DbSession, professional_id: CurrentProfessional) -> User:
    user = UserRepository(session).get_by_id(professional_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuário inativo",
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role not in ("admin", "superadmin") and not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito a administradores",
        )
    return user


def require_active_subscription(user: CurrentUser, session: DbSession) -> None:
    """Paywall server-side (hoje só havia banner no front). 402 se a clínica
    não tem trial nem assinatura ativos. Controlado por ENFORCE_SUBSCRIPTION."""
    if not settings.ENFORCE_SUBSCRIPTION:
        return
    if user.clinic_id is None or user.role == "superadmin" or user.is_superuser:
        return
    from app.repositories.coupon_repository import CouponRepository
    from app.repositories.plan_repository import PlanRepository
    from app.repositories.subscription_repository import SubscriptionRepository
    from app.services.billing_service import BillingService

    status_out = BillingService(
        subscription_repo=SubscriptionRepository(session),
        coupon_repo=CouponRepository(session),
        clinic_repo=ClinicRepository(session),
        plan_repo=PlanRepository(session),
    ).get_status(user.clinic_id)
    if not status_out.is_subscription_active:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Assinatura inativa. Regularize seu plano para continuar.",
        )


def require_superadmin(user: CurrentUser) -> User:
    if user.role != "superadmin" and not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito ao Super Admin",
        )
    return user


AdminUser = Annotated[User, Depends(require_admin)]
SuperAdminUser = Annotated[User, Depends(require_superadmin)]
GlobalSuperAdminUser = Annotated[User, Depends(require_superadmin)]


def resolve_clinic_scope(
    user: User,
    session: Session,
    scope: str = "me",
    target_professional_id: UUID | None = None,
) -> tuple[list[UUID], str, int]:
    """Resolve os professional_ids a serem consultados com base no escopo e permissões (GC-01, GC-02).

    Retorna: (target_professional_ids, resolved_scope, professionals_count)
    """
    if (scope == "me" or not scope) and target_professional_id in (None, user.id):
        return [user.id], "me", 1

    if user.role not in ("admin", "superadmin") and not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso a relatórios agregados ou de outros profissionais é restrito a administradores da clínica.",
        )

    if not user.clinic_id:
        return [user.id], "me", 1

    prof_repo = ProfessionalRepository(session, user.id)
    clinic_professionals = prof_repo.list_by_clinic(user.clinic_id)
    clinic_pids = [p.id for p in clinic_professionals]

    if user.id not in clinic_pids and not user.is_platform_account:
        clinic_pids.append(user.id)

    if target_professional_id is not None:
        if target_professional_id not in clinic_pids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Profissional informado não pertence a esta clínica.",
            )
        return [target_professional_id], "professional", 1

    return clinic_pids, "clinic", len(clinic_pids)


def get_event_service(
    session: DbSession, professional_id: CurrentProfessional
) -> EventService:
    return EventService(EventRepository(session, professional_id))


def get_patient_service(
    session: DbSession, professional_id: CurrentProfessional
) -> PatientService:
    return PatientService(
        PatientRepository(session, professional_id),
        procedure_repo=ProcedureRepository(session, professional_id),
        return_opportunity_repo=ReturnOpportunityRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
        evaluation_repo=EvaluationRepository(session, professional_id),
        anamnesis_repo=AnamnesisSubmissionRepository(session, professional_id),
        photo_repo=PatientPhotoRepository(session, professional_id),
        booking_repo=BookingRepository(session, professional_id),
        session_repo=SessionRepository(session, professional_id),
        sale_repo=SaleRepository(session, professional_id),
        sale_item_repo=SaleItemRepository(session, professional_id),
    )


def get_patient_merge_service(
    session: DbSession, professional_id: CurrentProfessional
) -> PatientMergeService:
    return PatientMergeService(PatientRepository(session, professional_id))


PatientMergeSvc = Annotated[PatientMergeService, Depends(get_patient_merge_service)]


def get_patient_timeline_service(
    session: DbSession, professional_id: CurrentProfessional
) -> PatientTimelineService:
    return PatientTimelineService(
        PatientRepository(session, professional_id),
        SessionRepository(session, professional_id),
        SaleRepository(session, professional_id),
        SaleItemRepository(session, professional_id),
        BookingRepository(session, professional_id),
        AnamnesisSubmissionRepository(session, professional_id),
        PatientPhotoRepository(session, professional_id),
        LoyaltyRepository(session, professional_id),
        ProfessionalRepository(session, professional_id),
    )


def get_procedure_service(
    session: DbSession, professional_id: CurrentProfessional
) -> ProcedureService:
    return ProcedureService(ProcedureRepository(session, professional_id))


def get_financial_settings_service(
    session: DbSession, professional_id: CurrentProfessional
) -> FinancialSettingsService:
    return FinancialSettingsService(
        FinancialSettingsRepository(session, professional_id)
    )


def get_payment_fee_rule_service(
    session: DbSession, professional_id: CurrentProfessional
) -> PaymentFeeRuleService:
    return PaymentFeeRuleService(PaymentFeeRuleRepository(session, professional_id))


def get_fixed_expense_service(
    session: DbSession, professional_id: CurrentProfessional
) -> FixedExpenseService:
    return FixedExpenseService(FixedExpenseRepository(session, professional_id))


def get_dashboard_service(
    session: DbSession, professional_id: CurrentProfessional
) -> DashboardService:
    return DashboardService(
        sale_repo=SaleRepository(session, professional_id),
        session_repo=SessionRepository(session, professional_id),
        fixed_expense_repo=FixedExpenseRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
        financial_settings_repo=FinancialSettingsRepository(session, professional_id),
    )


def get_procedure_ranking_service(
    session: DbSession, professional_id: CurrentProfessional
) -> ProcedureRankingService:
    return ProcedureRankingService(
        sale_item_repo=SaleItemRepository(session, professional_id),
        procedure_repo=ProcedureRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
        session_repo=SessionRepository(session, professional_id),
    )


def get_expenses_by_category_service(
    session: DbSession, professional_id: CurrentProfessional
) -> ExpensesByCategoryService:
    return ExpensesByCategoryService(
        fixed_expense_repo=FixedExpenseRepository(session, professional_id)
    )


def get_sale_service(
    session: DbSession, professional_id: CurrentProfessional
) -> SaleService:
    from app.repositories.loyalty_repository import LoyaltyRepository

    return SaleService(
        sale_repo=SaleRepository(session, professional_id),
        sale_item_repo=SaleItemRepository(session, professional_id),
        session_repo=SessionRepository(session, professional_id),
        procedure_repo=ProcedureRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
        financial_settings_repo=FinancialSettingsRepository(session, professional_id),
        payment_fee_rule_repo=PaymentFeeRuleRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
        booking_repo=BookingRepository(session, professional_id),
        return_opportunity_repo=ReturnOpportunityRepository(session, professional_id),
        loyalty_repo=LoyaltyRepository(session, professional_id),
        fixed_expense_repo=FixedExpenseRepository(session, professional_id),
        work_day_repo=WorkDayRepository(session, professional_id),
        sale_payment_repo=SalePaymentRepository(session, professional_id),
    )


def get_session_service(
    session: DbSession, professional_id: CurrentProfessional
) -> SessionService:
    return SessionService(
        session_repo=SessionRepository(session, professional_id),
        sale_item_repo=SaleItemRepository(session, professional_id),
        sale_repo=SaleRepository(session, professional_id),
        procedure_repo=ProcedureRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
        booking_repo=BookingRepository(session, professional_id),
        return_opportunity_repo=ReturnOpportunityRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
        anamnesis_repo=AnamnesisSubmissionRepository(session, professional_id),
    )


def get_retention_service(
    session: DbSession, professional_id: CurrentProfessional
) -> RetentionService:
    return RetentionService(
        return_opportunity_repo=ReturnOpportunityRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
        procedure_repo=ProcedureRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
    )


def get_booking_service(
    session: DbSession, professional_id: CurrentProfessional
) -> BookingService:
    return BookingService(
        booking_repo=BookingRepository(session, professional_id),
        session_repo=SessionRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
    )


def get_user_service(
    session: DbSession, professional_id: CurrentProfessional
) -> UserService:
    prof = ProfessionalRepository(session, professional_id).get_by_id(professional_id)
    clinic_id = prof.clinic_id if prof else None
    return UserService(
        user_repo=UserRepository(session, clinic_id=clinic_id),
        terms_repo=TermsAcceptanceRepository(session),
    )


def get_system_service(session: SystemDbSession) -> SystemService:
    return SystemService(UserRepository(session), session)


def get_signup_service(session: SystemDbSession) -> SignupService:
    return SignupService(
        user_repo=UserRepository(session),
        session=session,
        terms_repo=TermsAcceptanceRepository(session),
    )


def get_clinic_service(
    session: DbSession, professional_id: CurrentProfessional
) -> ClinicService:
    prof = ProfessionalRepository(session, professional_id).get_by_id(professional_id)
    clinic_id = prof.clinic_id if prof else None
    return ClinicService(ClinicRepository(session, clinic_id=clinic_id))


def get_system_clinic_service(session: SystemDbSession) -> ClinicService:
    return ClinicService(ClinicRepository(session))


def get_system_user_service(session: SystemDbSession) -> UserService:
    return UserService(
        user_repo=UserRepository(session),
        terms_repo=TermsAcceptanceRepository(session),
    )


def get_attribution_service(
    session: DbSession, professional_id: CurrentProfessional
) -> AttributionService:
    return AttributionService(
        opportunity_repo=ReturnOpportunityRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
        financial_settings_service=get_financial_settings_service(
            session, professional_id
        ),
        session_repo=SessionRepository(session, professional_id),
    )


def get_export_service(
    session: DbSession, professional_id: CurrentProfessional
) -> ExportService:
    return ExportService(
        patient_repo=PatientRepository(session, professional_id),
        sale_repo=SaleRepository(session, professional_id),
        session_repo=SessionRepository(session, professional_id),
        procedure_repo=ProcedureRepository(session, professional_id),
    )


EventSvc = Annotated[EventService, Depends(get_event_service)]
PatientSvc = Annotated[PatientService, Depends(get_patient_service)]
PatientTimelineSvc = Annotated[
    PatientTimelineService, Depends(get_patient_timeline_service)
]
ProcedureSvc = Annotated[ProcedureService, Depends(get_procedure_service)]
FinancialSettingsSvc = Annotated[
    FinancialSettingsService, Depends(get_financial_settings_service)
]
PaymentFeeRuleSvc = Annotated[
    PaymentFeeRuleService, Depends(get_payment_fee_rule_service)
]
FixedExpenseSvc = Annotated[FixedExpenseService, Depends(get_fixed_expense_service)]
SaleSvc = Annotated[SaleService, Depends(get_sale_service)]
DashboardSvc = Annotated[DashboardService, Depends(get_dashboard_service)]


def get_goal_suggestion_service(
    session: DbSession, professional_id: CurrentProfessional
) -> GoalSuggestionService:
    return GoalSuggestionService(
        sale_repo=SaleRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
    )


GoalSuggestionSvc = Annotated[GoalSuggestionService, Depends(get_goal_suggestion_service)]
ProcedureRankingSvc = Annotated[
    ProcedureRankingService, Depends(get_procedure_ranking_service)
]
ExpensesByCategorySvc = Annotated[
    ExpensesByCategoryService, Depends(get_expenses_by_category_service)
]
SessionSvc = Annotated[SessionService, Depends(get_session_service)]


def get_agenda_service(
    session: DbSession, professional_id: CurrentProfessional
) -> AgendaService:
    return AgendaService(
        session_service=get_session_service(session, professional_id),
        financial_settings_service=get_financial_settings_service(
            session, professional_id
        ),
        professional_repo=ProfessionalRepository(session, professional_id),
        work_day_repo=WorkDayRepository(session, professional_id),
        block_repo=ScheduleBlockRepository(session, professional_id),
    )


AgendaSvc = Annotated[AgendaService, Depends(get_agenda_service)]
RetentionSvc = Annotated[RetentionService, Depends(get_retention_service)]


def get_text_provider() -> TextProvider | None:
    """Provedor de IA de texto, montado pela configuração (AI_PROVIDER e chaves).
    Sem nenhum configurado devolve None e o produto usa o texto fixo. Os testes
    substituem esta dependência."""
    return build_provider(settings)


def get_ai_text_service(
    session: DbSession,
    professional_id: CurrentProfessional,
    provider: Annotated[TextProvider | None, Depends(get_text_provider)],
) -> AITextService:
    return AITextService(
        usage_repo=AIUsageRepository(session, professional_id),
        provider=provider,
        monthly_limit=settings.AI_MONTHLY_DRAFT_LIMIT,
    )


AITextSvc = Annotated[AITextService, Depends(get_ai_text_service)]
BookingSvc = Annotated[BookingService, Depends(get_booking_service)]
UserSvc = Annotated[UserService, Depends(get_user_service)]
SystemSvc = Annotated[SystemService, Depends(get_system_service)]
SignupSvc = Annotated[SignupService, Depends(get_signup_service)]
ClinicSvc = Annotated[ClinicService, Depends(get_clinic_service)]
SystemClinicSvc = Annotated[ClinicService, Depends(get_system_clinic_service)]
SystemUserSvc = Annotated[UserService, Depends(get_system_user_service)]
AttributionSvc = Annotated[AttributionService, Depends(get_attribution_service)]
ExportSvc = Annotated[ExportService, Depends(get_export_service)]


def get_weekly_summary_service(
    session: DbSession, professional_id: CurrentProfessional
) -> WeeklySummaryService:
    return WeeklySummaryService(
        sale_repo=SaleRepository(session, professional_id),
        return_opp_repo=ReturnOpportunityRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
    )


def get_anamnesis_service(
    session: DbSession, professional_id: CurrentProfessional
) -> AnamnesisService:
    return AnamnesisService(
        template_repo=AnamnesisTemplateRepository(session, professional_id),
        question_repo=AnamnesisQuestionRepository(session, professional_id),
        submission_repo=AnamnesisSubmissionRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
    )


AnamnesisSvc = Annotated[AnamnesisService, Depends(get_anamnesis_service)]


def get_evaluation_service(
    session: DbSession, professional_id: CurrentProfessional
) -> EvaluationService:
    return EvaluationService(
        question_repo=EvaluationQuestionRepository(session, professional_id),
        evaluation_repo=EvaluationRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
    )


EvaluationSvc = Annotated[EvaluationService, Depends(get_evaluation_service)]
WeeklySummarySvc = Annotated[WeeklySummaryService, Depends(get_weekly_summary_service)]


def get_patient_photo_service(
    session: DbSession, professional_id: CurrentProfessional
) -> PatientPhotoService:
    return PatientPhotoService(
        repo=PatientPhotoRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
        procedure_repo=ProcedureRepository(session, professional_id),
    )


PatientPhotoSvc = Annotated[PatientPhotoService, Depends(get_patient_photo_service)]


def get_vial_service(
    session: DbSession, professional_id: CurrentProfessional
) -> VialService:
    return VialService(
        repo=OpenVialRepository(session, professional_id),
        procedure_repo=ProcedureRepository(session, professional_id),
    )


VialSvc = Annotated[VialService, Depends(get_vial_service)]


def get_supply_service(
    session: DbSession, professional_id: CurrentProfessional
) -> SupplyService:
    return SupplyService(
        session=session,
        professional_id=professional_id,
        supply_repo=SupplyRepository(session, professional_id),
    )


SupplySvc = Annotated[SupplyService, Depends(get_supply_service)]


def get_billing_service(session: DbSession) -> "BillingService":
    from app.repositories.coupon_repository import CouponRepository
    from app.repositories.plan_repository import PlanRepository
    from app.repositories.subscription_repository import SubscriptionRepository
    from app.services.billing_service import BillingService

    return BillingService(
        subscription_repo=SubscriptionRepository(session),
        coupon_repo=CouponRepository(session),
        clinic_repo=ClinicRepository(session),
        plan_repo=PlanRepository(session),
    )


BillingSvc = Annotated["BillingService", Depends(get_billing_service)]


def get_campaign_service(
    session: DbSession, professional_id: CurrentProfessional
) -> "CampaignService":
    from app.repositories.campaign import CampaignTemplateRepository
    from app.services.campaign_service import CampaignService

    return CampaignService(
        repo=CampaignTemplateRepository(session, professional_id)
    )


CampaignSvc = Annotated["CampaignService", Depends(get_campaign_service)]


def get_loyalty_service(
    session: DbSession, professional_id: CurrentProfessional
) -> "LoyaltyService":
    from app.repositories.loyalty_repository import (
        LoyaltyRepository,
        LoyaltyRewardRepository,
    )
    from app.services.loyalty_service import LoyaltyService

    return LoyaltyService(
        loyalty_repo=LoyaltyRepository(session, professional_id),
        patient_repo=PatientRepository(session, professional_id),
        settings_repo=FinancialSettingsRepository(session, professional_id),
        professional_repo=ProfessionalRepository(session, professional_id),
        reward_repo=LoyaltyRewardRepository(session, professional_id),
    )



LoyaltySvc = Annotated["LoyaltyService", Depends(get_loyalty_service)]




# ==============================================================================
# Funcionalidades por plano (tela de Planos do Super Admin)
# ==============================================================================


def get_plan_service(session: DbSession) -> PlanService:
    from app.repositories.plan_repository import PlanRepository
    from app.repositories.subscription_repository import SubscriptionRepository

    return PlanService(PlanRepository(session), SubscriptionRepository(session))


PlanSvc = Annotated[PlanService, Depends(get_plan_service)]


def get_system_plan_service(session: SystemDbSession) -> PlanService:
    from app.repositories.plan_repository import PlanRepository
    from app.repositories.subscription_repository import SubscriptionRepository

    return PlanService(PlanRepository(session), SubscriptionRepository(session))


SystemPlanSvc = Annotated[PlanService, Depends(get_system_plan_service)]


def require_feature(feature_key: str):
    """Bloqueia a rota quando o plano da clínica tem a funcionalidade desligada.

    Super Admin passa (como no paywall). "Entrar como" usa o token da conta
    da clínica, então vê exatamente o que o plano dela libera."""

    def _check(user: CurrentUser, plans: PlanSvc) -> None:
        if user.role == "superadmin" or user.is_superuser:
            return
        if not plans.is_enabled(user.clinic_id, feature_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Esta funcionalidade não faz parte do plano da sua clínica.",
            )

    return _check


def get_assistant_service(
    session: DbSession, professional_id: CurrentProfessional
) -> "AssistantService":
    from app.repositories.assistant import (
        AssistantFaqRepository,
        AssistantQuestionRepository,
    )
    from app.repositories.procedure import ProcedureRepository
    from app.services.assistant_service import AssistantService

    return AssistantService(
        AssistantFaqRepository(session, professional_id),
        AssistantQuestionRepository(session, professional_id),
        ProcedureRepository(session, professional_id),
    )


AssistantSvc = Annotated["AssistantService", Depends(get_assistant_service)]
