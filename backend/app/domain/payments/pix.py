"""Pix "copia e cola" estático (BR Code, Manual de Padrões para Iniciação do Pix, BCB).

PURO: sem banco, sem I/O, sem float. Gera o texto que a cliente cola no app do banco.

Limite honesto (I7): é um código ESTÁTICO. O banco da profissional recebe o valor, mas o
sistema não é avisado — a conferência do recebimento continua manual. Só um Pix dinâmico,
emitido por um PSP, devolveria a confirmação automática.
"""

import re
import unicodedata
from decimal import Decimal

_EMAIL = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_PHONE = re.compile(r"^\+55\d{10,11}$")
_DIGITS = re.compile(r"^(\d{11}|\d{14})$")  # CPF ou CNPJ, só números


class InvalidPixKeyError(ValueError):
    pass


def normalize_pix_key(raw: str) -> str:
    """Valida o formato da chave Pix e a devolve normalizada.

    Telefone exige o +55 de propósito: 11 dígitos puros são ambíguos (CPF ou celular).
    """
    key = raw.strip()
    if _EMAIL.match(key.lower()):
        return key.lower()
    if _UUID.match(key.lower()):
        return key.lower()
    if _PHONE.match(key):
        return key
    digits = re.sub(r"[.\-/\s]", "", key)
    if _DIGITS.match(digits):
        return digits
    raise InvalidPixKeyError(
        "Chave Pix inválida. Use CPF/CNPJ (só números), telefone com +55, e-mail ou chave aleatória."
    )


def crc16_ccitt(data: bytes) -> int:
    """CRC-16/CCITT-FALSE (polinômio 0x1021, valor inicial 0xFFFF), exigido pelo BR Code."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def _ascii_upper(text: str, limit: int) -> str:
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    cleaned = re.sub(r"[^A-Za-z0-9 ]", "", folded).strip().upper()
    return cleaned[:limit].strip() or "NA"


def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def build_pix_payload(
    *,
    key: str,
    merchant_name: str,
    merchant_city: str = "BRASIL",
    amount: Decimal | None = None,
    txid: str = "***",
) -> str:
    """Monta o payload "copia e cola". `amount` vazio deixa a cliente digitar o valor."""
    account = _tlv("00", "br.gov.bcb.pix") + _tlv("01", normalize_pix_key(key))
    parts = [
        _tlv("00", "01"),
        _tlv("26", account),
        _tlv("52", "0000"),
        _tlv("53", "986"),
    ]
    if amount is not None:
        if amount <= 0:
            raise ValueError("O valor do Pix deve ser maior que zero")
        # Decimal -> texto sem passar por float: "200.00"
        parts.append(_tlv("54", f"{amount.quantize(Decimal('0.01')):f}"))
    parts += [
        _tlv("58", "BR"),
        _tlv("59", _ascii_upper(merchant_name, 25)),
        _tlv("60", _ascii_upper(merchant_city, 15)),
        _tlv("62", _tlv("05", re.sub(r"[^A-Za-z0-9*]", "", txid)[:25] or "***")),
    ]
    body = "".join(parts) + "6304"
    return f"{body}{crc16_ccitt(body.encode('ascii')):04X}"
