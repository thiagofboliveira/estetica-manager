"""Horário de funcionamento, folgas e bloqueios da agenda (RA-04)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentProfessional, DbSession
from app.repositories.financial_settings import FinancialSettingsRepository
from app.repositories.schedule import ScheduleBlockRepository, WorkDayRepository
from app.schemas.schedule import BlockCreate, BlockOut, WorkHoursIn, WorkHoursOut
from app.services.financial_settings_service import FinancialSettingsService
from app.services.schedule_service import BlockNotFoundError, ScheduleService

router = APIRouter(prefix="/schedule", tags=["schedule"])


def get_schedule_service(session: DbSession, professional_id: CurrentProfessional) -> ScheduleService:
    return ScheduleService(
        WorkDayRepository(session, professional_id),
        ScheduleBlockRepository(session, professional_id),
        FinancialSettingsService(FinancialSettingsRepository(session, professional_id)),
    )


ScheduleSvc = Annotated[ScheduleService, Depends(get_schedule_service)]


@router.get("/hours", response_model=WorkHoursOut)
def get_hours(svc: ScheduleSvc) -> WorkHoursOut:
    return svc.get_hours()


@router.put("/hours", response_model=WorkHoursOut)
def set_hours(body: WorkHoursIn, svc: ScheduleSvc) -> WorkHoursOut:
    return svc.set_hours(body)


@router.get("/blocks", response_model=list[BlockOut])
def list_blocks(svc: ScheduleSvc) -> list[BlockOut]:
    return [BlockOut.model_validate(b, from_attributes=True) for b in svc.list_blocks()]


@router.post("/blocks", response_model=BlockOut, status_code=status.HTTP_201_CREATED)
def add_block(body: BlockCreate, svc: ScheduleSvc) -> BlockOut:
    return BlockOut.model_validate(svc.add_block(body), from_attributes=True)


@router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_block(block_id: UUID, svc: ScheduleSvc) -> None:
    try:
        svc.delete_block(block_id)
    except BlockNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloqueio não encontrado") from exc
