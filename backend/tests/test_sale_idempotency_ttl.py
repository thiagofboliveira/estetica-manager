"""Idempotência de venda: chave expirada é liberada em vez de bater no índice único."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.schemas.sale import SaleCreate
from app.services import sale_service as ss
from app.services.sale_service import SaleService


def _dto() -> SaleCreate:
    return SaleCreate.model_validate(
        {
            "patient_id": str(uuid4()),
            "type": "SINGLE",
            "payment_method": "PIX",
            "items": [{"procedure_id": str(uuid4()), "quantity": 1}],
        }
    )


def _service(existing):
    sales = MagicMock()
    sales.find_by_idempotency_key.return_value = existing
    patients = MagicMock()
    patients.get.return_value = None  # corta o fluxo logo após a checagem de TTL
    mocks = {n: MagicMock() for n in (
        "sale_item_repo", "session_repo", "procedure_repo",
        "financial_settings_repo", "payment_fee_rule_repo", "professional_repo",
    )}
    svc = SaleService(sales, mocks["sale_item_repo"], mocks["session_repo"],
                      mocks["procedure_repo"], patients, mocks["financial_settings_repo"],
                      mocks["payment_fee_rule_repo"], mocks["professional_repo"])
    return svc, sales


def _existing(dto, age_hours):
    return SimpleNamespace(
        idempotency_key="k1",
        idempotency_body_hash=ss._hash_body(dto),
        created_at=datetime.now(UTC) - timedelta(hours=age_hours),
    )


def test_dentro_do_ttl_devolve_a_venda_existente():
    dto = _dto()
    existing = _existing(dto, age_hours=1)
    svc, sales = _service(existing)
    assert svc.create(dto, "k1") is existing
    sales.flush.assert_not_called()


def test_ttl_expirado_libera_a_chave_e_segue_o_fluxo_normal():
    dto = _dto()
    existing = _existing(dto, age_hours=ss.IDEMPOTENCY_TTL_HOURS + 1)
    svc, sales = _service(existing)
    with pytest.raises(ss.PatientNotFoundForSaleError):  # prova que seguiu o fluxo
        svc.create(dto, "k1")
    assert existing.idempotency_key is None
    assert existing.idempotency_body_hash is None
    sales.flush.assert_called_once()


def test_mesma_chave_com_corpo_diferente_conflita():
    existing = _existing(_dto(), age_hours=1)
    svc, _ = _service(existing)
    with pytest.raises(ss.IdempotencyKeyConflictError):
        svc.create(_dto(), "k1")
