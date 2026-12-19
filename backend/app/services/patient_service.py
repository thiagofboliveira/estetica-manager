from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from app.core.phone import InvalidPhoneError, normalize_br_phone
from app.core.tz import today_in_timezone
from app.domain.loyalty.rules import generate_referral_code
from app.domain.messaging.templates import build_whatsapp_link
from app.domain.retention.enums import ReturnOpportunityStatus
from app.models.patient import Gender, Patient
from app.models.return_opportunity import ReturnOpportunity
from app.repositories.anamnesis import AnamnesisSubmissionRepository
from app.repositories.booking import BookingRepository
from app.repositories.evaluation import EvaluationRepository
from app.repositories.patient import PatientRepository
from app.repositories.patient_photo_repository import PatientPhotoRepository
from app.repositories.procedure import ProcedureRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.return_opportunity import ReturnOpportunityRepository
from app.repositories.sale import SaleRepository
from app.repositories.sale_item import SaleItemRepository
from app.repositories.session import SessionRepository
from app.schemas.patient import (
    PatientBatchImportError,
    PatientBatchImportItem,
    PatientBatchImportRequest,
    PatientBatchImportResult,
    PatientBirthdayOut,
    PatientCreate,
    PatientOut,
    PatientUpdate,
)


class PatientNotFoundError(Exception):
    pass


class PatientService:
    def __init__(
        self,
        repo: PatientRepository,
        procedure_repo: ProcedureRepository | None = None,
        return_opportunity_repo: ReturnOpportunityRepository | None = None,
        professional_repo: ProfessionalRepository | None = None,
        evaluation_repo: EvaluationRepository | None = None,
        anamnesis_repo: AnamnesisSubmissionRepository | None = None,
        photo_repo: PatientPhotoRepository | None = None,
        booking_repo: BookingRepository | None = None,
        session_repo: SessionRepository | None = None,
        sale_repo: SaleRepository | None = None,
        sale_item_repo: SaleItemRepository | None = None,
    ) -> None:
        self._repo = repo
        self._procedures = procedure_repo
        self._return_opportunities = return_opportunity_repo
        self._professionals = professional_repo
        self._evaluations = evaluation_repo
        self._anamneses = anamnesis_repo
        self._photos = photo_repo
        self._bookings = booking_repo
        self._sessions = session_repo
        self._sales = sale_repo
        self._sale_items = sale_item_repo

    def list_by_phone(self, phone: str) -> list[Patient]:
        return self._repo.list_by_phone(phone)

    def create(self, dto: PatientCreate) -> Patient:
        phone = normalize_br_phone(dto.phone) if dto.phone else None
        consent_at = datetime.now(UTC) if dto.consent_whatsapp else None
        referral_code = generate_referral_code(dto.name)
        patient = Patient(
            name=dto.name,
            phone=phone,
            email=dto.email,
            birth_date=dto.birth_date,
            notes=dto.notes,
            consent_whatsapp=dto.consent_whatsapp,
            consent_at=consent_at,
            gender=dto.gender,
            referral_code=referral_code,
            referred_by_id=dto.referred_by_id,
            loyalty_points=0,
            vip_tier="BRONZE",
        )
        return self._repo.add(patient)

    def batch_import(
        self, request: PatientBatchImportRequest
    ) -> PatientBatchImportResult:
        """Importação em lote de pacientes com deduplicação por telefone e validação atômica (EPIC-S2-03, TASK-BACK-S2-14)."""
        existing_phones = self._repo.list_existing_phones()
        seen_batch_phones: set[str] = set()

        created_patient_pairs: list[tuple[Patient, PatientBatchImportItem]] = []
        errors: list[PatientBatchImportError] = []
        skipped_count = 0

        total_items = len(request.patients)

        for i, item in enumerate(request.patients):
            line_no = i + 1
            name = item.name.strip() if item.name else ""

            if not name:
                errors.append(
                    PatientBatchImportError(line=line_no, reason="Nome é obrigatório.")
                )
                continue

            normalized_phone: str | None = None
            if item.phone and item.phone.strip():
                try:
                    normalized_phone = normalize_br_phone(item.phone)
                except (InvalidPhoneError, ValueError):
                    # Validação suave: telefone malformado vira None com aviso
                    normalized_phone = None

            # Deduplicação: se telefone já existe no tenant ou neste lote, pula
            if normalized_phone:
                if (
                    normalized_phone in existing_phones
                    or normalized_phone in seen_batch_phones
                ):
                    skipped_count += 1
                    continue
                seen_batch_phones.add(normalized_phone)

            now = datetime.now(UTC)
            new_patient = Patient(
                id=uuid4(),
                name=name,
                phone=normalized_phone,
                email=item.email.strip() if item.email else None,
                notes=item.notes,
                consent_whatsapp=False,
                loyalty_points=0,
                vip_tier="BRONZE",
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            created_patient_pairs.append((new_patient, item))

        # Transação atômica: se houver erros críticos (> 20% das linhas), aborta
        if total_items > 0 and len(errors) / total_items > 0.20:
            return PatientBatchImportResult(
                created_count=0,
                skipped_count=0,
                opportunities_created_count=0,
                errors=errors,
                patients=[],
            )

        for p, _ in created_patient_pairs:
            self._repo.add(p)

        # G-12: Gerar oportunidades de retorno retroativas (source=IMPORT)
        opportunities_created_count = 0
        if (
            (
                request.generate_return_opportunities
                or request.default_procedure_id is not None
            )
            and self._return_opportunities is not None
            and self._procedures is not None
        ):
            prof = (
                self._professionals.get_by_id(self._repo._professional_id)
                if self._professionals
                else None
            )
            tz = prof.timezone if prof and prof.timezone else "America/Sao_Paulo"
            today = today_in_timezone(tz)

            for p, item in created_patient_pairs:
                target_proc_id = item.procedure_id or request.default_procedure_id
                if not target_proc_id:
                    continue
                proc = self._procedures.get(target_proc_id)
                if not proc:
                    continue

                interval = proc.return_interval_days or 0
                if item.last_visit_date:
                    due_date = item.last_visit_date + timedelta(days=interval)
                else:
                    due_date = today

                opp = ReturnOpportunity(
                    patient_id=p.id,
                    procedure_id=proc.id,
                    source="IMPORT",
                    due_date=due_date,
                    status=ReturnOpportunityStatus.OPEN,
                )
                self._return_opportunities.add(opp)
                opportunities_created_count += 1

        self._repo.flush()

        return PatientBatchImportResult(
            created_count=len(created_patient_pairs),
            skipped_count=skipped_count,
            opportunities_created_count=opportunities_created_count,
            errors=errors,
            patients=[PatientOut.model_validate(p) for p, _ in created_patient_pairs],
        )

    def get(self, patient_id: UUID) -> Patient:
        patient = self._repo.get(patient_id)
        if patient is None:
            raise PatientNotFoundError()
        return patient

    def list(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        gender: Gender | None = None,
        has_upcoming_booking: bool | None = None,
        has_completed_treatment: bool | None = None,
        vip_tier: str | None = None,
    ) -> list[Patient]:
        return self._repo.list(
            limit=limit,
            offset=offset,
            search=search,
            gender=gender,
            has_upcoming_booking=has_upcoming_booking,
            has_completed_treatment=has_completed_treatment,
            vip_tier=vip_tier,
        )

    def count(
        self,
        *,
        search: str | None = None,
        gender: Gender | None = None,
        has_upcoming_booking: bool | None = None,
        has_completed_treatment: bool | None = None,
        vip_tier: str | None = None,
    ) -> int:
        return self._repo.count(
            search=search,
            gender=gender,
            has_upcoming_booking=has_upcoming_booking,
            has_completed_treatment=has_completed_treatment,
            vip_tier=vip_tier,
        )

    def update(self, patient_id: UUID, dto: PatientUpdate) -> Patient:
        patient = self.get(patient_id)
        data = dto.model_dump(exclude_unset=True)

        consenting = data.pop("consent_whatsapp", None)
        if consenting is True and not patient.consent_whatsapp:
            patient.consent_at = datetime.now(UTC)
        patient.consent_whatsapp = (
            consenting if consenting is not None else patient.consent_whatsapp
        )

        if "phone" in data and data["phone"]:
            data["phone"] = normalize_br_phone(data["phone"])

        for field, value in data.items():
            setattr(patient, field, value)

        self._repo.flush()
        return patient

    def archive(self, patient_id: UUID) -> None:
        """DELETE = arquivar (is_active=False), nunca hard delete
        (MVP v6 §10 — concilia LGPD com retenção fiscal)."""
        patient = self.get(patient_id)
        patient.is_active = False
        self._repo.flush()

    def anonymize(self, patient_id: UUID) -> Patient:
        """Anonimização do paciente (LGPD Art. 18 VI + Art. 16 II, TASK-061).

        Preserva vendas e sessões para a guarda contábil (valores, datas,
        procedimentos), mas tira tudo que identifica a pessoa ou é dado de
        saúde: cadastro, fichas de anamnese (respostas, assinatura, IP),
        avaliações de pele, fotos e textos livres de reservas, sessões e
        vendas. Irreversível."""
        patient = self.get(patient_id)
        label = f"Anonimizado_{str(patient_id)[:8]}"
        patient.name = label
        patient.phone = None
        patient.email = None
        patient.notes = None
        patient.birth_date = None
        patient.gender = None
        # O código de indicação é derivado do nome (generate_referral_code).
        patient.referral_code = None
        patient.consent_whatsapp = False
        # Dado de saúde (avaliações de pele) não sobrevive à anonimização.
        if self._evaluations is not None:
            self._evaluations.delete_for_patient(patient_id)
        # Fichas de anamnese: a linha fica (histórico de que houve ficha e
        # aceite do termo), mas sem nada que identifique ou seja de saúde.
        if self._anamneses is not None:
            for sub in self._anamneses.list_by_patient(patient_id):
                sub.patient_name = label
                sub.patient_phone = None
                sub.answers = {}
                sub.has_risk_alerts = False
                sub.risk_alerts_summary = []
                sub.signature_name = None
                sub.signature_image = None
                sub.client_ip = None
        # Foto do rosto ou do corpo identifica a pessoa: apaga.
        if self._photos is not None:
            for photo in self._photos.list_all_for_patient(patient_id):
                self._photos.delete(photo)
        if self._bookings is not None:
            for booking in self._bookings.list_all_for_patient(patient_id):
                booking.patient_name_hint = None
                booking.patient_phone = None
                booking.note = None
        if self._sessions is not None:
            for session, _ in self._sessions.list_all_for_patient(patient_id):
                session.notes = None
        if self._sales is not None:
            for sale in self._sales.list_all_for_patient(patient_id):
                sale.notes = None
        patient.anonymized_at = datetime.now(UTC)
        patient.is_active = False
        self._repo.flush()
        return patient

    def opt_out(self, patient_id: UUID) -> Patient:
        """Registra opt-out de mensagens/WhatsApp (TASK-060, LGPD Art. 11)."""
        patient = self.get(patient_id)
        patient.opted_out_at = datetime.now(UTC)
        patient.consent_whatsapp = False
        self._repo.flush()
        return patient

    def export_data(self, patient_id: UUID) -> dict:
        """Exportação estruturada de dados do titular para portabilidade
        (LGPD Art. 18, II e V, TASK-062): cadastro, fichas de anamnese com
        as perguntas, avaliações, fotos, reservas, sessões e vendas."""
        patient = self.get(patient_id)
        return {
            "id": str(patient.id),
            "name": patient.name,
            "phone": patient.phone,
            "email": patient.email,
            "birth_date": _iso(patient.birth_date),
            "gender": str(patient.gender) if patient.gender else None,
            "notes": patient.notes,
            "consent_whatsapp": patient.consent_whatsapp,
            "consent_at": _iso(patient.consent_at),
            "opted_out_at": _iso(patient.opted_out_at),
            "anonymized_at": _iso(patient.anonymized_at),
            "is_active": patient.is_active,
            "loyalty_points": patient.loyalty_points,
            "created_at": _iso(patient.created_at),
            "updated_at": _iso(patient.updated_at),
            "evaluations": [
                {
                    "evaluated_at": e.evaluated_at.isoformat(),
                    "answers": e.answers,
                }
                for e in (
                    self._evaluations.list_by_patient(patient_id)
                    if self._evaluations is not None
                    else []
                )
            ],
            "anamneses": self._export_anamneses(patient_id),
            "photos": [
                {
                    "photo_type": str(p.photo_type),
                    "procedure": p.procedure.name if p.procedure else None,
                    "caption": p.caption,
                    "captured_at": _iso(p.captured_at),
                    "authorized_social_media": p.authorized_social_media,
                    "image_url": p.image_url,
                }
                for p in (
                    self._photos.list_all_for_patient(patient_id)
                    if self._photos is not None
                    else []
                )
            ],
            "bookings": [
                {
                    "scheduled_at": _iso(b.scheduled_at),
                    "status": str(b.status),
                    "procedure": b.procedure.name if b.procedure else None,
                    "note": b.note,
                }
                for b in (
                    self._bookings.list_all_for_patient(patient_id)
                    if self._bookings is not None
                    else []
                )
            ],
            "sessions": [
                {
                    "procedure": proc_name,
                    "status": str(s.status),
                    "scheduled_at": _iso(s.scheduled_at),
                    "completed_at": _iso(s.completed_at),
                    "notes": s.notes,
                }
                for s, proc_name in (
                    self._sessions.list_all_for_patient(patient_id)
                    if self._sessions is not None
                    else []
                )
            ],
            "sales": self._export_sales(patient_id),
        }

    def _export_anamneses(self, patient_id: UUID) -> list[dict]:
        if self._anamneses is None:
            return []
        subs = [
            s
            for s in self._anamneses.list_by_patient(patient_id)
            # link enviado e nunca preenchido: não há dado
            if s.submitted_at is not None
        ]
        forms = self._anamneses.form_titles(list({s.template_id for s in subs}))
        out: list[dict] = []
        for sub in subs:
            form_title, titles = forms.get(sub.template_id, (None, {}))
            out.append(
                {
                    "form": form_title,
                    "submitted_at": _iso(sub.submitted_at),
                    "answers": [
                        {"question": titles.get(qid, qid), "answer": value}
                        for qid, value in (sub.answers or {}).items()
                    ],
                    "risk_alerts": sub.risk_alerts_summary or [],
                    "terms_accepted": sub.tcle_accepted,
                    "terms_accepted_at": _iso(sub.tcle_accepted_at),
                    "signature_name": sub.signature_name,
                }
            )
        return out

    def _export_sales(self, patient_id: UUID) -> list[dict]:
        if self._sales is None:
            return []
        sales = self._sales.list_all_for_patient(patient_id)
        names = (
            self._sale_items.procedure_names_by_sale([s.id for s in sales])
            if self._sale_items is not None and sales
            else {}
        )
        return [
            {
                "sold_at": _iso(s.sold_at),
                "status": str(s.status),
                "procedures": names.get(s.id, []),
                # I1: dinheiro sai como string, nunca float.
                "gross_amount": str(s.gross_amount),
                "payment_method": str(s.payment_method),
                "installments": s.installments,
            }
            for s in sales
        ]

    def list_birthdays(self, month: int | None = None) -> list[PatientBirthdayOut]:
        patients = self._repo.list_birthdays(month=month)
        today = today_in_timezone("America/Sao_Paulo")

        meses = [
            "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
            "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
        ]

        result: list[PatientBirthdayOut] = []
        for p in patients:
            if not p.birth_date:
                continue
            b_day = p.birth_date.day
            b_month = p.birth_date.month

            # Trata ano bissexto para 29 de fevereiro
            safe_day = 28 if b_month == 2 and b_day == 29 else b_day

            try:
                this_year_bday = date(today.year, b_month, safe_day)
            except ValueError:
                this_year_bday = date(today.year, b_month, 28)

            if this_year_bday < today:
                try:
                    next_bday = date(today.year + 1, b_month, safe_day)
                except ValueError:
                    next_bday = date(today.year + 1, b_month, 28)
            else:
                next_bday = this_year_bday

            days_until = (next_bday - today).days
            is_today = days_until == 0

            first_name = p.name.strip().split()[0] if p.name else ""
            wpp_msg = (
                f"Oi {first_name}! 🎉 Passando para te desejar um Feliz Aniversário! "
                f"Muita saúde, alegria e momentos especiais neste novo ciclo. "
                f"Para comemorar, preparamos um presente especial para você: "
                f"um mimo exclusivo no seu próximo procedimento este mês! Vamos agendar seu momento de autocuidado? ✨"
            )
            # Sem consentimento de WhatsApp não se monta o link: a fila de relacionamento
            # não pode induzir a profissional a escrever para quem não autorizou.
            consent = bool(p.consent_whatsapp)
            wpp_link = build_whatsapp_link(p.phone, wpp_msg) if p.phone and consent else None

            result.append(
                PatientBirthdayOut(
                    patient_id=p.id,
                    patient_name=p.name,
                    patient_phone=p.phone,
                    birth_date=p.birth_date,
                    day=b_day,
                    month=b_month,
                    days_until=days_until,
                    is_today=is_today,
                    formatted_date=f"{b_day} de {meses[b_month - 1]}",
                    whatsapp_url=wpp_link,
                    consent_whatsapp=consent,
                )
            )

        result.sort(key=lambda item: item.days_until)
        return result


def _iso(value: date | datetime | None) -> str | None:
    return value.isoformat() if value is not None else None
