"""Mesclagem de pacientes duplicadas (RC-03).

A "principal" fica com todo o histórico da "duplicada", que é desativada (nunca apagada:
o registro explica de onde veio cada venda antiga) e perde o telefone e o código de indicação,
para as próximas buscas por telefone e por código caírem na principal.
"""

from datetime import UTC, datetime
from uuid import UUID

from app.domain.loyalty.rules import determine_vip_tier
from app.models.patient import Patient
from app.repositories.patient import PatientRepository


class PatientNotFoundError(Exception):
    pass


class PatientMergeError(Exception):
    """Mesclagem recusada (mesma paciente, anonimizada ou inativa)."""


class PatientMergeService:
    def __init__(self, repo: PatientRepository) -> None:
        self._repo = repo

    def _get(self, patient_id: UUID) -> Patient:
        patient = self._repo.get(patient_id)
        if patient is None:
            raise PatientNotFoundError()
        return patient

    def duplicate_groups(self) -> list[dict]:
        groups = self._repo.duplicate_phone_groups()
        counts = self._repo.sales_counts([p.id for g in groups for p in g])
        return [
            {
                "phone": group[0].phone,
                "patients": [
                    {"id": p.id, "name": p.name, "sales_count": counts.get(p.id, 0), "created_at": p.created_at}
                    for p in group
                ],
            }
            for group in groups
        ]

    def merge(self, primary_id: UUID, duplicate_id: UUID) -> tuple[Patient, dict[str, int]]:
        if primary_id == duplicate_id:
            raise PatientMergeError("Escolha dois cadastros diferentes para mesclar.")
        primary = self._get(primary_id)
        duplicate = self._get(duplicate_id)
        for p in (primary, duplicate):
            if p.anonymized_at is not None:
                raise PatientMergeError("Cadastro anonimizado não pode ser mesclado (LGPD).")
            if not p.is_active:
                raise PatientMergeError("Só é possível mesclar cadastros ativos.")

        moved = self._repo.reassign_references(duplicate.id, primary.id)

        # Dados que a principal não tem, vêm da duplicada. O que a principal já tem, vence.
        primary.email = primary.email or duplicate.email
        primary.birth_date = primary.birth_date or duplicate.birth_date
        primary.gender = primary.gender or duplicate.gender
        if duplicate.notes and duplicate.notes != primary.notes:
            joined = f"[Da ficha mesclada de {duplicate.name}] {duplicate.notes}"
            primary.notes = f"{primary.notes}\n\n{joined}" if primary.notes else joined

        # LGPD: vale a regra mais restritiva. Quem pediu para não receber mensagens em QUALQUER
        # das fichas não passa a receber por causa da mesclagem; e a mesclagem nunca concede
        # consentimento que a principal não tinha.
        opted_out = [t for t in (primary.opted_out_at, duplicate.opted_out_at) if t is not None]
        if opted_out:
            primary.opted_out_at = min(opted_out)
            primary.consent_whatsapp = False

        # Pontos somam (as transações já foram movidas); o nível acompanha o total.
        primary.loyalty_points += duplicate.loyalty_points
        primary.vip_tier = determine_vip_tier(primary.loyalty_points).value
        duplicate.loyalty_points = 0

        now = datetime.now(UTC).strftime("%d/%m/%Y")
        duplicate.notes = f"Mesclada em {primary.name} ({now}). Histórico movido para o cadastro principal."
        duplicate.phone = None  # buscas por telefone passam a achar só a principal
        duplicate.referral_code = None  # o código da principal é o que vale
        duplicate.is_active = False

        self._repo.flush()
        return primary, moved
