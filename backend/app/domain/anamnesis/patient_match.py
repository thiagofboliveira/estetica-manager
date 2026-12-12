"""Qual cliente é dona de uma ficha de anamnese que chegou solta (sem cliente nem reserva).

Ligar errado é pior que deixar solta: o alerta clínico e o TCLE de uma pessoa iriam para a
ficha de outra (dado sensível de saúde, LGPD art. 11). Por isso a regra é estrita: o telefone
já filtrou as candidatas; aqui só se liga se o PRIMEIRO NOME também bater com exatamente uma.
Mãe e filha no mesmo celular se separam pelo nome; duas "Ana" no mesmo número ficam soltas.
"""

import unicodedata
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class PatientCandidate:
    id: UUID
    name: str


def _first_name(name: str) -> str:
    parts = (name or "").strip().split()
    if not parts:
        return ""
    folded = unicodedata.normalize("NFKD", parts[0].casefold())
    return "".join(c for c in folded if not unicodedata.combining(c))


def pick_patient(typed_name: str, same_phone: list[PatientCandidate]) -> UUID | None:
    """A cliente com o mesmo telefone e o mesmo primeiro nome, se for exatamente uma."""
    wanted = _first_name(typed_name)
    if len(wanted) < 2:
        return None
    matches = [c for c in same_phone if _first_name(c.name) == wanted]
    return matches[0].id if len(matches) == 1 else None
