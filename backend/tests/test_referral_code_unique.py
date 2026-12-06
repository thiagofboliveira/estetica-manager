"""Migration 0040: referral_code é único (case-insensitive) no Postgres real."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db.session import get_tenant_session
from app.models.patient import Patient

pytestmark = pytest.mark.skipif(
    not settings.DEV_AUTH_SECRET, reason="requer DEV_AUTH_SECRET + Postgres real"
)

PROFESSIONAL_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


def test_codigo_duplicado_e_recusado_mesmo_com_caixa_diferente():
    code = "TST-" + uuid.uuid4().hex[:6].upper()
    gen = get_tenant_session(PROFESSIONAL_ID)
    s = next(gen)
    try:
        s.add(Patient(professional_id=PROFESSIONAL_ID, name="A", referral_code=code))
        s.flush()
        s.add(Patient(professional_id=PROFESSIONAL_ID, name="B", referral_code=code.lower()))
        with pytest.raises(IntegrityError):
            s.flush()
    finally:
        s.rollback()
        gen.close()
