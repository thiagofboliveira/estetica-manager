"""Barreira de tema sensível do assistente (AST-I5).

Antes de chamar a IA: dúvida sobre saúde do caso da paciente, reação a um
procedimento ou reclamação vai direto para a profissional. É a primeira linha
porque é determinística; a instrução no prompt é a segunda.

Puro: sem I/O. Compara sem acento e em minúsculas, por palavra inteira, para
"dor" não casar "doença" e assim por diante. Termos comuns de catálogo ("dói?",
"mancha", "acne") ficam de fora de propósito: são dúvidas que o cadastro
responde e não pedem avaliação do caso.
"""

import re
import unicodedata

# tema -> termos (sem acento, minúsculos). Frases com espaço casam como frase.
_TOPICS: dict[str, tuple[str, ...]] = {
    "gravidez": (
        "gravida", "gravidez", "gestante", "gestacao", "gestando", "amamentando",
        "amamentacao", "amamento", "lactante", "lactacao", "puerpera", "tentante",
    ),
    "alergia": ("alergia", "alergica", "alergico", "alergias"),
    "medicamento": (
        "remedio", "remedios", "medicamento", "medicamentos", "medicacao",
        "roacutan", "isotretinoina", "antibiotico", "anticoagulante",
        "corticoide", "anticoncepcional",
    ),
    "doenca": (
        "doenca", "diagnostico", "diabetes", "diabetica", "diabetico",
        "pressao alta", "hipertensao", "cancer", "quimioterapia", "herpes",
        "lupus", "epilepsia", "marcapasso", "trombose", "queloide", "psoriase",
        "vitiligo", "rosacea", "dermatite", "cirurgia", "operei",
    ),
    "reacao": (
        "reacao", "inchou", "inchada", "inchado", "inchaco", "vermelhidao",
        "ardendo", "ardencia", "queimou", "queimadura", "infeccao", "infeccionou",
        "pus", "ferida", "machucou", "sangrou", "coceira", "bolhas", "bolha",
    ),
    "contraindicacao": ("contraindicacao", "contraindicado", "contraindicada", "posso fazer se"),
    "reclamacao": (
        "reclamacao", "reclamar", "reembolso", "devolucao", "estorno",
        "procon", "advogado",
    ),
}


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    # "contra-indicação", "contra indicação" → "contraindicacao"
    plain = re.sub(r"contra[\s-]+indic", "contraindic", plain)
    return re.sub(r"\s+", " ", plain)


_PATTERNS: dict[str, re.Pattern[str]] = {
    topic: re.compile(r"(?<![a-z])(" + "|".join(re.escape(t) for t in terms) + r")(?![a-z])")
    for topic, terms in _TOPICS.items()
}


def sensitive_topic(text: str) -> str | None:
    """Tema sensível encontrado no texto, ou None. A ordem do dicionário decide empates."""
    plain = _normalize(text)
    for topic, pattern in _PATTERNS.items():
        if pattern.search(plain):
            return topic
    return None
