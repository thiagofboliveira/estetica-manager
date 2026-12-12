"""Linha do tempo da paciente (RC-01): lê dos repositórios (todos
TenantRepository), converte em fatos e delega a montagem ao domínio."""

from uuid import UUID

from app.domain.patients import timeline as tl
from app.repositories.anamnesis import AnamnesisSubmissionRepository
from app.repositories.booking import BookingRepository
from app.repositories.loyalty_repository import LoyaltyRepository
from app.repositories.patient import PatientRepository
from app.repositories.patient_photo_repository import PatientPhotoRepository
from app.repositories.professional import ProfessionalRepository
from app.repositories.sale import SaleRepository
from app.repositories.sale_item import SaleItemRepository
from app.repositories.session import SessionRepository
from app.services.patient_service import PatientNotFoundError
from app.services.sale_legs import payment_legs


class PatientTimelineService:
    def __init__(
        self,
        patients: PatientRepository,
        sessions: SessionRepository,
        sales: SaleRepository,
        sale_items: SaleItemRepository,
        bookings: BookingRepository,
        anamneses: AnamnesisSubmissionRepository,
        photos: PatientPhotoRepository,
        loyalty: LoyaltyRepository,
        professionals: ProfessionalRepository,
    ) -> None:
        self._patients = patients
        self._sessions = sessions
        self._sales = sales
        self._sale_items = sale_items
        self._bookings = bookings
        self._anamneses = anamneses
        self._photos = photos
        self._loyalty = loyalty
        self._professionals = professionals

    def get(
        self, patient_id: UUID, *, limit: int = tl.DEFAULT_LIMIT, offset: int = 0
    ) -> tuple[list[tl.TimelineEvent], bool]:
        # Paciente de outro tenant não é encontrada pelo repositório -> 404.
        if self._patients.get(patient_id) is None:
            raise PatientNotFoundError()

        tz_name = self._professionals.get_current().timezone
        # Cada fonte devolve no máximo offset+limit+1 mais recentes: o
        # suficiente para a página pedida e para saber se há mais.
        n = offset + limit + 1
        events: list[tl.TimelineEvent] = []

        for s, proc_name, total in self._sessions.list_timeline_for_patient(patient_id, n):
            ev = tl.session_event(
                tl.SessionFact(
                    id=s.id,
                    status=str(s.status),
                    procedure_name=proc_name,
                    sequence_number=s.sequence_number,
                    total_sessions=total,
                    scheduled_at=s.scheduled_at,
                    completed_at=s.completed_at,
                    updated_at=s.updated_at,
                )
            )
            if ev:
                events.append(ev)

        sales = self._sales.list_for_patient(patient_id, n)
        names = self._sale_items.procedure_names_by_sale([s.id for s in sales])
        for sale in sales:
            events.append(
                tl.sale_event(
                    tl.SaleFact(
                        id=sale.id,
                        status=str(sale.status),
                        gross_amount=sale.gross_amount,
                        payment_method=str(sale.payment_method),
                        installments=sale.installments,
                        procedure_names=names.get(sale.id, []),
                        sold_at=sale.sold_at,
                        created_at=sale.created_at,
                        payments=tuple(
                            (leg.payment_method, leg.installments, leg.amount)
                            for leg in payment_legs(sale)
                        )
                        if len(sale.payments) > 1
                        else (),
                    ),
                    tz_name,
                )
            )

        for b in self._bookings.list_open_for_patient(patient_id, n):
            events.append(
                tl.booking_event(
                    tl.BookingFact(
                        id=b.id,
                        scheduled_at=b.scheduled_at,
                        procedure_name=b.procedure.name if b.procedure else None,
                    )
                )
            )

        for a in self._anamneses.list_submitted_for_patient(patient_id, n):
            assert a.submitted_at is not None
            events.append(
                tl.anamnesis_event(
                    tl.AnamnesisFact(
                        id=a.id,
                        submitted_at=a.submitted_at,
                        has_risk_alerts=a.has_risk_alerts,
                    )
                )
            )

        for p in self._photos.list_recent_for_patient(patient_id, n):
            events.append(
                tl.photo_event(
                    tl.PhotoFact(
                        id=p.id,
                        photo_type=str(p.photo_type),
                        captured_at=p.captured_at,
                        procedure_name=p.procedure.name if p.procedure else None,
                    )
                )
            )

        for t in self._loyalty.list_for_patient(patient_id, n):
            events.append(
                tl.loyalty_event(
                    tl.LoyaltyFact(
                        id=t.id,
                        transaction_type=str(t.transaction_type),
                        points=t.points,
                        description=t.description,
                        created_at=t.created_at,
                    )
                )
            )

        return tl.paginate(events, limit=limit, offset=offset)
