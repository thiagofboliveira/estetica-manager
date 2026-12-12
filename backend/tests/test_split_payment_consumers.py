"""RV-02: caixa, recebíveis, dashboard, recibo, exportação e linha do tempo enxergam a venda dividida."""

import uuid
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.domain.financial.cash_day import DaySale, summarize_day
from app.domain.financial.dashboard import PeriodKind, SaleForDashboard, build_dashboard
from app.domain.financial.receivables import project_monthly_receivables
from app.main import app
from app.services.sale_legs import payment_legs, receivable_inputs

D = Decimal


# ---------- puro: caixa do dia ----------


def _legs(status: str = "ACTIVE", profit: str = "50.00") -> list[DaySale]:
    """Venda de 300: Pix 100 (sem taxa) + crédito 200 (taxa 10)."""
    return [
        DaySale("PIX", status, D("100.00"), D("0.00"), D(profit), is_primary=True),
        DaySale("CREDIT", status, D("200.00"), D("10.00"), D("0.00"), is_primary=False),
    ]


def test_caixa_soma_cada_forma_da_venda_dividida_e_conta_a_venda_uma_vez() -> None:
    s = summarize_day(_legs())
    assert s.sales_count == 1
    assert [(m.payment_method, m.gross, m.fee, m.net, m.on_the_day) for m in s.by_method] == [
        ("PIX", D("100.00"), D("0.00"), D("100.00"), True),
        ("CREDIT", D("200.00"), D("10.00"), D("190.00"), False),
    ]
    assert s.gross_total == D("300.00")
    assert s.received_on_the_day == D("100.00")  # só a parte do Pix entra no dia
    assert s.to_receive == D("190.00")  # o crédito fica a receber
    assert s.net_profit_total == D("50.00")  # lucro da venda, uma vez só


def test_venda_dividida_cancelada_conta_uma_venda_e_o_valor_todo() -> None:
    s = summarize_day(_legs(status="CANCELLED"))
    assert (s.sales_count, s.voided_count, s.voided_gross) == (0, 1, D("300.00"))
    assert s.by_method == []


# ---------- puro: recebíveis e dashboard ----------


def _sale_obj(*, split: bool, anticipates: bool = False) -> SimpleNamespace:
    payments = (
        [
            SimpleNamespace(payment_method="PIX", installments=1, amount=D("100.00"), fee_amount=D("0.00"),
                            expected_receipt_date=date(2026, 8, 5), anticipated=False),
            SimpleNamespace(payment_method="CREDIT", installments=3, amount=D("200.00"), fee_amount=D("10.00"),
                            expected_receipt_date=date(2026, 11, 3), anticipated=anticipates),
        ]
        if split
        else []
    )
    return SimpleNamespace(
        id=uuid.uuid4(), sold_at=date(2026, 8, 5), payment_method="CREDIT" if split else "PIX", installments=3 if split else 1,
        gross_amount=D("300.00"), fee_amount_applied=D("10.00") if split else D("0.00"),
        expected_receipt_date=date(2026, 11, 3) if split else date(2026, 8, 5),
        snapshot_payload={"anticipates_all": anticipates}, payments=payments,
    )


def test_pernas_de_venda_de_uma_forma_so_sao_uma_perna_com_o_valor_todo() -> None:
    legs = payment_legs(_sale_obj(split=False))
    assert len(legs) == 1 and legs[0].amount == D("300.00") and legs[0].payment_method == "PIX"


def test_pernas_da_venda_dividida_fecham_com_a_venda() -> None:
    sale = _sale_obj(split=True)
    legs = payment_legs(sale)
    assert sum((leg.amount for leg in legs), D("0.00")) == sale.gross_amount
    assert sum((leg.fee_amount for leg in legs), D("0.00")) == sale.fee_amount_applied


def test_recebiveis_da_venda_dividida_pix_no_mes_e_credito_em_3_parcelas() -> None:
    proj = project_monthly_receivables(receivable_inputs(_sale_obj(split=True)), reference_date=date(2026, 8, 1), months_ahead=5)
    by_month = {p.year_month: p.total_amount for p in proj}
    assert by_month["2026-08"] == D("100.00")  # Pix, líquido
    # crédito 3x: líquido 190,00 em 3 parcelas de 30/60/90 dias (05/09, 05/10, 04/11)
    assert by_month["2026-09"] + by_month["2026-10"] + by_month["2026-11"] == D("190.00")
    assert sum(by_month.values(), D("0.00")) == D("290.00")


def test_pix_nao_e_projetado_em_d_mais_2_so_porque_a_antecipacao_esta_ligada() -> None:
    """Antecipação é do crédito. Pix cai no dia, com ou sem a antecipação ligada."""
    inputs = receivable_inputs(_sale_obj(split=True, anticipates=True))
    pix = next(i for i in inputs if i.payment_method == "PIX")
    credit = next(i for i in inputs if i.payment_method == "CREDIT")
    assert pix.is_anticipated is False and credit.is_anticipated is True


def test_a_receber_do_dashboard_conta_so_a_parte_que_ainda_nao_entrou() -> None:
    today = date(2026, 8, 5)
    split = SaleForDashboard(
        gross_amount=D("300.00"), net_profit=D("50.00"), expected_receipt_date=date(2026, 11, 3), sold_at=today,
        receipts=((D("100.00"), today), (D("200.00"), date(2026, 11, 3))),
    )
    plain = SaleForDashboard(gross_amount=D("80.00"), net_profit=D("10.00"), expected_receipt_date=date(2026, 9, 1), sold_at=today)
    r = build_dashboard(
        sales=[split, plain], session_count=0, fixed_expenses=[], period_kind=PeriodKind.MONTH,
        today=today, date_to=today, has_any_sale_ever=True,
    )
    # 200 do crédito da venda dividida + 80 da venda inteira a prazo; os 100 do Pix já entraram.
    assert r.receivable_amount == D("280.00")
    assert r.gross_revenue == D("380.00")  # o faturamento segue contando a venda inteira
    assert r.sale_count == 2


# ---------- integração ----------

pytestmark_db = pytest.mark.skipif(not settings.DEV_AUTH_SECRET, reason="requer Postgres real")


def _headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/dev/login').json()['access_token']}"}


def _setup(client: TestClient, h: dict) -> tuple[str, str]:
    m = uuid.uuid4().hex[:8]
    pat = client.post("/api/v1/patients", json={"name": f"Cons {m}", "phone": "11987654321"}, headers=h).json()["id"]
    proc = client.post(
        "/api/v1/procedures", json={"name": f"Proc {m}", "price": "300.00", "estimated_cost": "30.00"}, headers=h
    ).json()["id"]
    return pat, proc


def _split_sale(client: TestClient, h: dict, pat: str, proc: str) -> dict:
    res = client.post(
        "/api/v1/sales",
        json={
            "patient_id": pat,
            "type": "SINGLE",
            "items": [{"procedure_id": proc, "quantity": 1}],
            "payments": [
                {"payment_method": "PIX", "amount": "100.00"},
                {"payment_method": "CREDIT", "installments": 3, "amount": "200.00"},
            ],
        },
        headers={**h, "Idempotency-Key": f"cons-{uuid.uuid4().hex}"},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _by_method(cash: dict) -> dict[str, dict]:
    return {m["payment_method"]: m for m in cash["by_method"]}


@pytestmark_db
def test_caixa_do_dia_soma_cada_forma_da_venda_dividida() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    before = client.get("/api/v1/cash/day", headers=h).json()
    sale = _split_sale(client, h, pat, proc)
    try:
        after = client.get("/api/v1/cash/day", headers=h).json()
        b, a = _by_method(before), _by_method(after)
        d_pix = D(a["PIX"]["gross"]) - D(b.get("PIX", {"gross": "0"})["gross"])
        d_credit = D(a["CREDIT"]["gross"]) - D(b.get("CREDIT", {"gross": "0"})["gross"])
        assert (d_pix, d_credit) == (D("100.00"), D("200.00"))
        assert after["sales_count"] - before["sales_count"] == 1  # uma venda, não duas
        assert D(after["gross_total"]) - D(before["gross_total"]) == D("300.00")
        assert D(after["net_profit_total"]) - D(before["net_profit_total"]) == D(sale["net_profit"])
    finally:
        client.post(f"/api/v1/sales/{sale['id']}/cancel", headers=h)


@pytestmark_db
def test_a_receber_do_dashboard_sobe_so_pela_parte_a_prazo() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    before = D(client.get("/api/v1/dashboard?period=this_month", headers=h).json()["receivable_amount"])
    sale = _split_sale(client, h, pat, proc)
    try:
        after = D(client.get("/api/v1/dashboard?period=this_month", headers=h).json()["receivable_amount"])
        assert after - before == D("200.00")  # o Pix de 100 já entrou; o crédito de 200 ainda não
    finally:
        client.post(f"/api/v1/sales/{sale['id']}/cancel", headers=h)


@pytestmark_db
def test_recibo_lista_cada_forma_e_a_cobranca_pix_e_so_da_parte_do_pix() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    sale = _split_sale(client, h, pat, proc)
    try:
        res = client.get(f"/api/v1/sales/{sale['id']}/receipt", headers=h)
        assert res.status_code == 200, res.text
        r = res.json()
        assert r["amount"] == "300.00"
        assert r["pix_amount"] == "100.00"
        assert "Pix R$ 100,00" in r["receipt_message"]
        assert "Cartão de crédito em 3x R$ 200,00" in r["receipt_message"]
    finally:
        client.post(f"/api/v1/sales/{sale['id']}/cancel", headers=h)


@pytestmark_db
def test_linha_do_tempo_da_ficha_mostra_as_formas() -> None:
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    sale = _split_sale(client, h, pat, proc)
    try:
        items = client.get(f"/api/v1/patients/{pat}/timeline", headers=h).json()["items"]
        venda = next(i for i in items if i["type"] == "SALE")
        assert venda["detail"] == "Pagamento: Pix R$ 100,00 + Crédito em 3x R$ 200,00"
        assert venda["amount"] == "300.00"
    finally:
        client.post(f"/api/v1/sales/{sale['id']}/cancel", headers=h)


@pytestmark_db
def test_venda_dividida_aparece_nas_duas_formas_na_exportacao() -> None:
    from app.db.session import get_tenant_session
    from app.repositories.patient import PatientRepository
    from app.repositories.procedure import ProcedureRepository
    from app.repositories.sale import SaleRepository
    from app.repositories.session import SessionRepository
    from app.services.export_service import ExportService

    pid = uuid.UUID("00000000-0000-0000-0000-000000000001")
    client = TestClient(app)
    h = _headers(client)
    pat, proc = _setup(client, h)
    sale = _split_sale(client, h, pat, proc)
    gen = get_tenant_session(pid)
    session = next(gen)
    try:
        svc = ExportService(
            patient_repo=PatientRepository(session, pid),
            sale_repo=SaleRepository(session, pid),
            session_repo=SessionRepository(session, pid),
            procedure_repo=ProcedureRepository(session, pid),
        )
        linha = next(row for row in svc.export_sales_csv().splitlines() if sale["id"] in row)
        # Colunas numéricas continuam numéricas (forma principal = maior valor); o detalhe vai no fim.
        assert ";CREDIT;3;" in linha
        assert linha.endswith(";PIX 1x 100,00 + CREDIT 3x 200,00")
    finally:
        gen.close()
        client.post(f"/api/v1/sales/{sale['id']}/cancel", headers=h)
