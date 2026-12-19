"""Repository para Anamnese Digital (AN-04)."""

from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import joinedload

from app.models.anamnesis import (
    AnamnesisQuestion,
    AnamnesisSubmission,
    AnamnesisTemplate,
)
from app.repositories.base import TenantRepository


class AnamnesisTemplateRepository(TenantRepository[AnamnesisTemplate]):
    model = AnamnesisTemplate

    def get_default_with_questions(self) -> AnamnesisTemplate | None:
        stmt = (
            self._scoped()
            .where(
                AnamnesisTemplate.is_default == True,  # noqa: E712
                AnamnesisTemplate.is_active == True,  # noqa: E712
            )
            .options(joinedload(AnamnesisTemplate.questions))
        )
        return self._session.scalars(stmt).unique().first()

    def get_by_id(self, template_id: UUID) -> AnamnesisTemplate | None:
        stmt = (
            self._scoped()
            .where(AnamnesisTemplate.id == template_id)
            .options(joinedload(AnamnesisTemplate.questions))
        )
        return self._session.scalars(stmt).unique().first()


class AnamnesisQuestionRepository(TenantRepository[AnamnesisQuestion]):
    model = AnamnesisQuestion

    def list_by_template(
        self, template_id: UUID, active_only: bool = True
    ) -> list[AnamnesisQuestion]:
        stmt = self._scoped().where(AnamnesisQuestion.template_id == template_id)
        if active_only:
            stmt = stmt.where(AnamnesisQuestion.is_active == True)  # noqa: E712
        stmt = stmt.order_by(
            AnamnesisQuestion.order_index.asc(), AnamnesisQuestion.created_at.asc()
        )
        return list(self._session.scalars(stmt))

    def get_by_id(self, question_id: UUID) -> AnamnesisQuestion | None:
        stmt = self._scoped().where(AnamnesisQuestion.id == question_id)
        return self._session.scalar(stmt)

    def reorder(self, template_id: UUID, items: list[tuple[UUID, int]]) -> None:
        for q_id, order_idx in items:
            self._session.execute(
                update(AnamnesisQuestion)
                .where(
                    AnamnesisQuestion.id == q_id,
                    AnamnesisQuestion.template_id == template_id,
                    AnamnesisQuestion.professional_id == self._professional_id,
                )
                .values(order_index=order_idx)
            )


class AnamnesisSubmissionRepository(TenantRepository[AnamnesisSubmission]):
    model = AnamnesisSubmission

    def get_by_token(self, token: str) -> AnamnesisSubmission | None:
        stmt = self._scoped().where(AnamnesisSubmission.public_token == token)
        return self._session.scalar(stmt)

    def list_by_patient(self, patient_id: UUID) -> list[AnamnesisSubmission]:
        stmt = (
            self._scoped()
            .where(AnamnesisSubmission.patient_id == patient_id)
            .order_by(
                AnamnesisSubmission.submitted_at.desc().nullslast(),
                AnamnesisSubmission.created_at.desc(),
            )
        )
        return list(self._session.scalars(stmt))

    def list_by_booking(self, booking_id: UUID) -> list[AnamnesisSubmission]:
        stmt = (
            self._scoped()
            .where(AnamnesisSubmission.booking_id == booking_id)
            .order_by(AnamnesisSubmission.created_at.desc())
        )
        return list(self._session.scalars(stmt))

    def risk_alerts_for(
        self, patient_ids: list[UUID], booking_ids: list[UUID]
    ) -> tuple[dict[UUID, list[str]], dict[UUID, list[str]]]:
        """Alertas clínicos das fichas já preenchidas, por paciente e por reserva.

        Uma consulta só para a agenda inteira (evita N consultas, uma por card). A
        ficha mais recente vem primeiro; alertas repetidos entre fichas aparecem uma vez.
        """
        if not patient_ids and not booking_ids:
            return {}, {}
        conditions = []
        if patient_ids:
            conditions.append(AnamnesisSubmission.patient_id.in_(patient_ids))
        if booking_ids:
            conditions.append(AnamnesisSubmission.booking_id.in_(booking_ids))
        stmt = (
            self._scoped()
            .where(
                AnamnesisSubmission.has_risk_alerts.is_(True),
                AnamnesisSubmission.submitted_at.is_not(None),
                or_(*conditions),
            )
            .order_by(AnamnesisSubmission.submitted_at.desc())
        )
        by_patient: dict[UUID, list[str]] = {}
        by_booking: dict[UUID, list[str]] = {}
        for sub in self._session.scalars(stmt):
            for target, key in ((by_patient, sub.patient_id), (by_booking, sub.booking_id)):
                if key is None:
                    continue
                seen = target.setdefault(key, [])
                for alert in sub.risk_alerts_summary or []:
                    if alert not in seen:
                        seen.append(alert)
        return by_patient, by_booking

    def submitted_for(
        self, patient_ids: list[UUID], booking_ids: list[UUID]
    ) -> tuple[set[UUID], set[UUID]]:
        """Pacientes e reservas com ao menos uma ficha já preenchida (uma consulta só)."""
        if not patient_ids and not booking_ids:
            return set(), set()
        conditions = []
        if patient_ids:
            conditions.append(AnamnesisSubmission.patient_id.in_(patient_ids))
        if booking_ids:
            conditions.append(AnamnesisSubmission.booking_id.in_(booking_ids))
        stmt = self._scoped().where(
            AnamnesisSubmission.submitted_at.is_not(None), or_(*conditions)
        )
        patients: set[UUID] = set()
        bookings: set[UUID] = set()
        for sub in self._session.scalars(stmt):
            if sub.patient_id is not None:
                patients.add(sub.patient_id)
            if sub.booking_id is not None:
                bookings.add(sub.booking_id)
        return patients, bookings

    def _listing(self, *, include_pending: bool, only_unlinked: bool):
        stmt = self._scoped()
        if not include_pending:
            # Ficha vazia (link gerado e nunca respondido) só polui a lista; o link segue valendo.
            stmt = stmt.where(AnamnesisSubmission.submitted_at.is_not(None))
        if only_unlinked:
            stmt = stmt.where(
                AnamnesisSubmission.patient_id.is_(None),
                AnamnesisSubmission.booking_id.is_(None),
            )
        return stmt

    def count_all(self, *, include_pending: bool = True, only_unlinked: bool = False) -> int:
        stmt = select(func.count()).select_from(
            self._listing(include_pending=include_pending, only_unlinked=only_unlinked).subquery()
        )
        return int(self._session.scalar(stmt) or 0)

    def list_recent(
        self,
        limit: int = 50,
        offset: int = 0,
        *,
        include_pending: bool = True,
        only_unlinked: bool = False,
    ) -> list[AnamnesisSubmission]:
        stmt = (
            self._listing(include_pending=include_pending, only_unlinked=only_unlinked)
            .order_by(
                AnamnesisSubmission.submitted_at.desc().nullslast(),
                AnamnesisSubmission.created_at.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt))

    def form_titles(
        self, template_ids: list[UUID]
    ) -> dict[UUID, tuple[str, dict[str, str]]]:
        """Título de cada modelo e o texto de cada pergunta (por id em
        texto, como as respostas são gravadas), inclusive perguntas já
        desativadas: a exportação precisa dizer o que foi perguntado."""
        if not template_ids:
            return {}
        templates = self._session.execute(
            select(AnamnesisTemplate.id, AnamnesisTemplate.title).where(
                AnamnesisTemplate.id.in_(template_ids),
                AnamnesisTemplate.professional_id == self._professional_id,
            )
        ).all()
        out: dict[UUID, tuple[str, dict[str, str]]] = {
            tid: (title, {}) for tid, title in templates
        }
        questions = self._session.execute(
            select(
                AnamnesisQuestion.template_id,
                AnamnesisQuestion.id,
                AnamnesisQuestion.title,
            ).where(
                AnamnesisQuestion.template_id.in_(list(out)),
                AnamnesisQuestion.professional_id == self._professional_id,
            )
        ).all()
        for tid, qid, title in questions:
            out[tid][1][str(qid)] = title
        return out

    def list_submitted_for_patient(
        self, patient_id: UUID, limit: int
    ) -> list[AnamnesisSubmission]:
        """Fichas já preenchidas (submitted_at) da paciente, mais recentes primeiro."""
        stmt = (
            self._scoped()
            .where(
                AnamnesisSubmission.patient_id == patient_id,
                AnamnesisSubmission.submitted_at.is_not(None),
            )
            .order_by(AnamnesisSubmission.submitted_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt))
