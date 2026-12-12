from pydantic import Field

from app.schemas.base import InputSchema, OutputSchema
from app.schemas.types import MoneyOut


class PixSettingsIn(InputSchema):
    # null ou vazio apaga a chave.
    pix_key: str | None = Field(default=None, max_length=77)


class PixSettingsOut(OutputSchema):
    pix_key: str | None = None


class ReceiptOut(OutputSchema):
    amount: MoneyOut
    payment_method: str
    # Recibo (pagamento já recebido). Sempre disponível.
    receipt_message: str
    # Cobrança por Pix. Só existe se a venda é Pix E a profissional cadastrou a chave.
    charge_message: str | None = None
    pix_payload: str | None = None
    # Quanto desta venda é pago no Pix (RV-02). Igual a `amount` na venda toda no Pix; menor na
    # venda dividida. Nulo se nenhuma parte é Pix.
    pix_amount: MoneyOut | None = None
    pix_configured: bool
    patient_name: str
    patient_phone: str | None = None
    consent_whatsapp: bool = False
