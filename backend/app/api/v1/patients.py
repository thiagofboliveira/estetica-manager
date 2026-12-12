from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import (
    EventSvc,
    PatientImportRateLimit,
    PatientMergeSvc,
    PatientSvc,
    PatientTimelineSvc,
)
from app.core.phone import InvalidPhoneError, normalize_br_phone
from app.domain.events import EventName
from app.domain.patients.timeline import DEFAULT_LIMIT
from app.models.patient import Gender
from app.schemas.patient import (
    DuplicateGroupOut,
    PatientBatchImportRequest,
    PatientBatchImportResult,
    PatientBirthdayOut,
    PatientCreate,
    PatientListOut,
    PatientMergeIn,
    PatientMergeOut,
    PatientOut,
    PatientUpdate,
    PhoneMatchOut,
)
from app.schemas.patient_timeline import PatientTimelineOut, TimelineEventOut
from app.services.patient_merge_service import PatientMergeError
from app.services.patient_merge_service import (
    PatientNotFoundError as MergePatientNotFoundError,
)
from app.services.patient_service import PatientNotFoundError

router = APIRouter(prefix="/patients", tags=["patients"])


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
def create_patient(payload: PatientCreate, svc: PatientSvc) -> PatientOut:
    return PatientOut.model_validate(svc.create(payload))


@router.post("/import", response_model=PatientBatchImportResult)
def import_patients(
    payload: PatientBatchImportRequest,
    svc: PatientSvc,
    events: EventSvc,
    _rate_limit: PatientImportRateLimit,
) -> PatientBatchImportResult:
    """Importa pacientes em lote com deduplicação por telefone (EPIC-S2-03, TASK-BACK-S2-15).

    Limitado a 3 chamadas/hora por profissional (AC-07)."""
    result = svc.batch_import(payload)
    if result.created_count > 0:
        events.track_first(EventName.FIRST_PATIENT_IMPORTED)
    return result


@router.get("", response_model=PatientListOut)
def list_patients(
    svc: PatientSvc,
    search: str | None = Query(default=None),
    gender: Gender | None = Query(default=None),
    has_upcoming_booking: bool | None = Query(default=None),
    has_completed_treatment: bool | None = Query(default=None),
    vip_tier: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> PatientListOut:
    offset = (page - 1) * page_size
    patients = svc.list(
        limit=page_size,
        offset=offset,
        search=search,
        gender=gender,
        has_upcoming_booking=has_upcoming_booking,
        has_completed_treatment=has_completed_treatment,
        vip_tier=vip_tier,
    )
    return PatientListOut(
        items=[PatientOut.model_validate(p) for p in patients],
        total_count=svc.count(
            search=search,
            gender=gender,
            has_upcoming_booking=has_upcoming_booking,
            has_completed_treatment=has_completed_treatment,
            vip_tier=vip_tier,
        ),
        page=page,
        page_size=page_size,
    )


@router.get("/birthdays", response_model=list[PatientBirthdayOut])
def list_patient_birthdays(
    svc: PatientSvc,
    month: int | None = Query(default=None, ge=1, le=12),
) -> list[PatientBirthdayOut]:
    return svc.list_birthdays(month=month)


@router.get("/duplicates", response_model=list[DuplicateGroupOut])
def list_duplicate_patients(merge: PatientMergeSvc) -> list[DuplicateGroupOut]:
    """Cadastros ativos que dividem o mesmo telefone. Pode ser duplicidade de verdade ou uma
    família que usa o mesmo número: por isso a mesclagem é sempre uma escolha da profissional."""
    return [DuplicateGroupOut.model_validate(g) for g in merge.duplicate_groups()]


@router.get("/by-phone", response_model=list[PhoneMatchOut])
def patients_by_phone(svc: PatientSvc, phone: str = Query(min_length=8, max_length=30)) -> list[PhoneMatchOut]:
    """Aviso ao cadastrar: já existe cliente com este telefone? Só avisa, nunca bloqueia."""
    try:
        normalized = normalize_br_phone(phone)
    except InvalidPhoneError:
        return []
    return [PhoneMatchOut(id=p.id, name=p.name) for p in svc.list_by_phone(normalized)]


@router.post("/{patient_id}/merge", response_model=PatientMergeOut)
def merge_patients(patient_id: UUID, payload: PatientMergeIn, merge: PatientMergeSvc) -> PatientMergeOut:
    """Mescla `duplicate_id` em `patient_id` (a principal): o histórico todo vai para a principal."""
    try:
        primary, moved = merge.merge(patient_id, payload.duplicate_id)
    except MergePatientNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paciente não encontrada") from exc
    except PatientMergeError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    return PatientMergeOut(patient=PatientOut.model_validate(primary), moved=moved)


@router.get("/{patient_id}/timeline", response_model=PatientTimelineOut)
def get_patient_timeline(
    patient_id: UUID,
    svc: PatientTimelineSvc,
    limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> PatientTimelineOut:
    """Linha do tempo da paciente (RC-01), mais recente primeiro. Não inclui
    mensagens de WhatsApp: o sistema não as armazena."""
    try:
        events, has_more = svc.get(patient_id, limit=limit, offset=offset)
    except PatientNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Paciente não encontrada"
        ) from exc
    return PatientTimelineOut(
        items=[
            TimelineEventOut.model_validate(e, from_attributes=True) for e in events
        ],
        limit=limit,
        offset=offset,
        has_more=has_more,
    )


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: UUID, svc: PatientSvc) -> PatientOut:
    try:
        patient = svc.get(patient_id)
    except PatientNotFoundError as exc:
        # 404, nunca 403: "existe mas não é seu" já vaza a existência
        # do recurso de outro tenant.
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Paciente não encontrada"
        ) from exc
    return PatientOut.model_validate(patient)


@router.patch("/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: UUID, payload: PatientUpdate, svc: PatientSvc
) -> PatientOut:
    try:
        patient = svc.update(patient_id, payload)
    except PatientNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Paciente não encontrada"
        ) from exc
    return PatientOut.model_validate(patient)


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_patient(patient_id: UUID, svc: PatientSvc) -> None:
    """Arquiva (is_active=False). Nunca hard delete — ver MVP v6 §10."""
    try:
        svc.archive(patient_id)
    except PatientNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Paciente não encontrada"
        ) from exc


@router.post("/{patient_id}/anonymize", response_model=PatientOut)
def anonymize_patient(patient_id: UUID, svc: PatientSvc) -> PatientOut:
    """Anonimiza os dados pessoais do paciente atendendo à LGPD (TASK-061)."""
    try:
        patient = svc.anonymize(patient_id)
        return PatientOut.model_validate(patient)
    except PatientNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Paciente não encontrada"
        ) from exc


@router.post("/{patient_id}/opt-out", response_model=PatientOut)
def opt_out_patient(patient_id: UUID, svc: PatientSvc) -> PatientOut:
    """Registra opt-out de mensagens de WhatsApp para o paciente (TASK-060)."""
    try:
        patient = svc.opt_out(patient_id)
        return PatientOut.model_validate(patient)
    except PatientNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Paciente não encontrada"
        ) from exc


@router.get("/{patient_id}/export")
def export_patient_data(patient_id: UUID, svc: PatientSvc) -> dict:
    """Exporta os dados do titular em formato legível e interoperável para portabilidade (LGPD Art. 18, V, TASK-062)."""
    try:
        return svc.export_data(patient_id)
    except PatientNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Paciente não encontrada"
        ) from exc
