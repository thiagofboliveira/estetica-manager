"""RV-04: Pix copia e cola estático (domínio puro)."""

from decimal import Decimal

import pytest

from app.domain.payments.pix import (
    InvalidPixKeyError,
    build_pix_payload,
    crc16_ccitt,
    normalize_pix_key,
)


def _parse(payload: str) -> dict[str, str]:
    """Lê o TLV de primeiro nível (ID de 2 dígitos + tamanho de 2 dígitos + valor)."""
    out, i = {}, 0
    while i < len(payload):
        tag, size = payload[i : i + 2], int(payload[i + 2 : i + 4])
        out[tag] = payload[i + 4 : i + 4 + size]
        i += 4 + size
    return out


def test_crc16_ccitt_false_vetor_padrao() -> None:
    assert crc16_ccitt(b"123456789") == 0x29B1


def test_payload_tem_crc_valido_e_campos_obrigatorios() -> None:
    p = build_pix_payload(key="a@b.com", merchant_name="Fabiana Bezerra", amount=Decimal("200.00"))
    fields = _parse(p)
    assert fields["00"] == "01" and fields["53"] == "986" and fields["58"] == "BR"
    assert fields["54"] == "200.00"
    assert "br.gov.bcb.pix" in fields["26"] and "a@b.com" in fields["26"]
    # O CRC cobre tudo até o "6304" inclusive.
    assert p[-4:] == f"{crc16_ccitt(p[:-4].encode()):04X}"
    assert fields["63"] == p[-4:]


def test_valor_vira_texto_sem_float() -> None:
    p = build_pix_payload(key="a@b.com", merchant_name="X", amount=Decimal("1234.5"))
    assert _parse(p)["54"] == "1234.50"
    assert "54" not in _parse(build_pix_payload(key="a@b.com", merchant_name="X"))  # sem valor


def test_nome_e_cidade_sem_acento_e_no_limite() -> None:
    p = build_pix_payload(
        key="a@b.com",
        merchant_name="Dra. Fabiana Bezerra de Oliveira Souza Çãõ",
        merchant_city="São José dos Campos do Norte",
    )
    f = _parse(p)
    assert len(f["59"]) <= 25 and f["59"].isascii() and f["59"] == f["59"].upper()
    assert len(f["60"]) <= 15 and f["60"].isascii()
    assert f["59"].startswith("DRA FABIANA BEZERRA")


def test_valor_zero_ou_negativo_e_recusado() -> None:
    with pytest.raises(ValueError):
        build_pix_payload(key="a@b.com", merchant_name="X", amount=Decimal("0.00"))


@pytest.mark.parametrize(
    "raw,esperado",
    [
        ("  Fulana@Exemplo.COM ", "fulana@exemplo.com"),
        ("+5587988130231", "+5587988130231"),
        ("123.456.789-09", "12345678909"),
        ("12.345.678/0001-90", "12345678000190"),
        ("123E4567-E89B-12D3-A456-426614174000", "123e4567-e89b-12d3-a456-426614174000"),
    ],
)
def test_chaves_validas_sao_normalizadas(raw: str, esperado: str) -> None:
    assert normalize_pix_key(raw) == esperado


@pytest.mark.parametrize("raw", ["", "abc", "87988130231x", "+55123", "a@b", "1234567890"])
def test_chaves_invalidas_sao_recusadas(raw: str) -> None:
    with pytest.raises(InvalidPixKeyError):
        normalize_pix_key(raw)
