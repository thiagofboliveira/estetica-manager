"""Máscara de dados pessoais no texto livre do assistente (AST-S2).

A paciente vai digitar telefone, CPF ou e-mail mesmo com o aviso do chat.
Esses dados não podem ir para o banco nem, na fase 2, para o provedor de IA.
Puro: sem I/O. A ordem importa: e-mail e CPF antes do telefone, porque os
dígitos de um CPF também casariam com o padrão de telefone.
"""

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# 000.000.000-00, 00000000000 (11 dígitos colados também podem ser celular,
# mas os dois são dado pessoal: mascarar como CPF não perde nada).
_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
# +55 (31) 98765-4321, 31 98765 4321, 987654321, 3333-4444
_PHONE = re.compile(r"(?<!\d)(\+?55[\s-]?)?(\(?\d{2}\)?[\s-]?)?9?\d{4}[\s-]?\d{4}(?!\d)")

EMAIL_MASK = "[e-mail]"
CPF_MASK = "[CPF]"
PHONE_MASK = "[telefone]"


def mask_personal_data(text: str) -> str:
    """Troca e-mail, CPF e telefone por marcadores. Preço ("R$ 250") e datas passam."""
    text = _EMAIL.sub(EMAIL_MASK, text)
    text = _CPF.sub(CPF_MASK, text)
    return _PHONE.sub(PHONE_MASK, text)
