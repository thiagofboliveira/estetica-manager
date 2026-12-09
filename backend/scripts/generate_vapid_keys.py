"""Gera o par de chaves VAPID para Web Push. Rode uma vez e guarde no ambiente.

    .venv/bin/python scripts/generate_vapid_keys.py

Cole as três linhas no .env (dev) e nas variáveis do deploy (prod). Trocar a
chave invalida todas as inscrições existentes — as clientes precisam reativar.
"""

import base64

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid01


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


vapid = Vapid01()
vapid.generate_keys()
private_raw = vapid.private_key.private_numbers().private_value.to_bytes(32, "big")
public_raw = vapid.public_key.public_bytes(
    serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
)
print(f"VAPID_PRIVATE_KEY={_b64url(private_raw)}")
print(f"VAPID_PUBLIC_KEY={_b64url(public_raw)}")
print("VAPID_SUBJECT=mailto:contato@seudominio.com.br")
