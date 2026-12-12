"""Monta as formas de pagamento (pernas) de uma Sale para quem precisa somar por forma (RV-02)."""

from app.domain.financial.dashboard import SaleForDashboard
from app.domain.financial.payment_legs import PaymentLeg
from app.domain.financial.receivables import SaleReceivableInput
from app.models.sale import Sale


def _method(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


def payment_legs(sale: Sale) -> list[PaymentLeg]:
    """Venda dividida: uma perna por linha de `sale_payments`. Venda de uma forma só: uma perna
    com o valor todo, lida das colunas da própria venda (não há linha em sale_payments)."""
    if sale.payments:
        return [
            PaymentLeg(
                payment_method=_method(p.payment_method),
                installments=p.installments,
                amount=p.amount,
                fee_amount=p.fee_amount,
                expected_receipt_date=p.expected_receipt_date,
                anticipated=p.anticipated,
            )
            for p in sale.payments
        ]
    method = _method(sale.payment_method)
    return [
        PaymentLeg(
            payment_method=method,
            installments=sale.installments,
            amount=sale.gross_amount,
            fee_amount=sale.fee_amount_applied,
            expected_receipt_date=sale.expected_receipt_date,
            anticipated=method == "CREDIT" and bool((sale.snapshot_payload or {}).get("anticipates_all", False)),
        )
    ]


def dashboard_sale(sale: Sale) -> SaleForDashboard:
    """Recorte da venda para o dashboard. `receipts` leva quando cada forma entra, para o "a receber"
    de uma venda dividida (parte Pix já recebida, parte cartão a prazo) não virar tudo de uma vez."""
    return SaleForDashboard(
        gross_amount=sale.gross_amount,
        net_profit=sale.net_profit,
        expected_receipt_date=sale.expected_receipt_date,
        sold_at=sale.sold_at,
        receipts=tuple((leg.amount, leg.expected_receipt_date) for leg in payment_legs(sale)),
    )


def receivable_inputs(sale: Sale) -> list[SaleReceivableInput]:
    """Uma entrada de projeção de recebíveis por forma de pagamento da venda."""
    return [
        SaleReceivableInput(
            sale_id=str(sale.id),
            sold_at=sale.sold_at,
            payment_method=leg.payment_method,
            installments=leg.installments,
            net_received_amount=leg.amount - leg.fee_amount,
            is_anticipated=leg.anticipated,
        )
        for leg in payment_legs(sale)
    ]
