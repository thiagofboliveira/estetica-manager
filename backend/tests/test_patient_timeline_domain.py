"""RC-01: montagem pura da linha do tempo (sem banco)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from app.domain.patients import timeline as tl

TZ = "America/Sao_Paulo"


def _dt(d: int, h: int = 12) -> datetime:
    return datetime(2026, 5, d, h, 0, tzinfo=UTC)


def _session(status="COMPLETED", seq=1, total=1, sched=None, done=None):
    return tl.SessionFact(
        id=uuid4(), status=status, procedure_name="Limpeza de pele",
        sequence_number=seq, total_sessions=total,
        scheduled_at=sched, completed_at=done, updated_at=_dt(1),
    )


def test_sessao_concluida_com_sequencia_e_sem_dinheiro():
    ev = tl.session_event(_session(seq=2, total=5, done=_dt(10)))
    assert ev.title == "Atendimento concluído: Limpeza de pele"
    assert ev.detail == "Sessão 2 de 5"
    assert ev.amount is None
    assert ev.occurred_at == _dt(10)


def test_sessao_avulsa_nao_tem_sequencia():
    assert tl.session_event(_session(total=1, done=_dt(3))).detail is None


def test_sessoes_pending_e_expired_ficam_fora():
    assert tl.session_event(_session(status="PENDING")) is None
    assert tl.session_event(_session(status="EXPIRED")) is None


def test_status_da_sessao_vira_titulo():
    titles = {
        s: tl.session_event(_session(status=s, sched=_dt(5))).title
        for s in ("SCHEDULED", "CONFIRMED", "NO_SHOW", "CANCELLED")
    }
    assert titles["SCHEDULED"].startswith("Atendimento agendado")
    assert titles["CONFIRMED"].startswith("Atendimento confirmado")
    assert titles["NO_SHOW"].startswith("Faltou")
    assert titles["CANCELLED"].startswith("Atendimento cancelado")


def _sale(status="ACTIVE", sold=date(2026, 5, 10), created=_dt(10, 15), method="CREDIT", inst=3):
    return tl.SaleFact(
        id=uuid4(), status=status, gross_amount=Decimal("1250.50"),
        payment_method=method, installments=inst,
        procedure_names=["Peeling", "Peeling", "Botox"], sold_at=sold, created_at=created,
    )


def test_venda_traz_valor_decimal_forma_e_procedimentos_sem_repetir():
    ev = tl.sale_event(_sale(), TZ)
    assert ev.amount == Decimal("1250.50")
    assert ev.title == "Venda: Peeling, Botox"
    assert ev.detail == "Pagamento: Crédito em 3x"
    assert ev.status == "ACTIVE"
    assert tl.sale_event(_sale(status="REFUNDED"), TZ).title.startswith("Venda estornada")
    assert tl.sale_event(_sale(status="CANCELLED"), TZ).title.startswith("Venda cancelada")


def test_instante_da_venda_respeita_o_dia_local_i4():
    # 02:00 UTC de 11/05 = 23:00 de 10/05 em São Paulo: o dia local é 10.
    created = datetime(2026, 5, 11, 2, 0, tzinfo=UTC)
    assert tl.sale_occurred_at(date(2026, 5, 10), created, TZ) == created
    # Venda retroativa: meio-dia local (15:00 UTC) do dia informado.
    back = tl.sale_occurred_at(date(2026, 5, 2), created, TZ)
    assert back == datetime(2026, 5, 2, 15, 0, tzinfo=UTC)


def test_anamnese_sinaliza_risco_sem_respostas():
    risk = tl.anamnesis_event(tl.AnamnesisFact(id=uuid4(), submitted_at=_dt(4), has_risk_alerts=True))
    ok = tl.anamnesis_event(tl.AnamnesisFact(id=uuid4(), submitted_at=_dt(4), has_risk_alerts=False))
    assert risk.status == "RISK_ALERT" and "alerta" in risk.detail
    assert ok.status == "OK" and ok.detail is None


def test_foto_e_fidelidade_e_reserva():
    photo = tl.photo_event(tl.PhotoFact(id=uuid4(), photo_type="BEFORE", captured_at=_dt(2), procedure_name="Botox"))
    assert photo.title == "Foto do antes" and photo.detail == "Botox"
    loy = tl.loyalty_event(tl.LoyaltyFact(id=uuid4(), transaction_type="REDEEMED", points=-100, description="Resgate", created_at=_dt(3)))
    assert loy.title == "-100 pontos de fidelidade"
    one = tl.loyalty_event(tl.LoyaltyFact(id=uuid4(), transaction_type="EARNED", points=1, description="", created_at=_dt(3)))
    assert one.title == "+1 ponto de fidelidade" and one.detail is None
    book = tl.booking_event(tl.BookingFact(id=uuid4(), scheduled_at=_dt(20), procedure_name=None))
    assert book.title == "Reserva de horário" and book.status == "SCHEDULED"


def test_ordem_decrescente_empate_estavel_e_paginacao():
    events = [
        tl.photo_event(tl.PhotoFact(id=uuid4(), photo_type="AFTER", captured_at=_dt(d), procedure_name=None))
        for d in (1, 5, 3, 5, 2)
    ]
    ordered = tl.sort_events(events)
    assert [e.occurred_at.day for e in ordered] == [5, 5, 3, 2, 1]
    assert tl.sort_events(list(reversed(events))) == ordered  # estável

    page1, more1 = tl.paginate(events, limit=2, offset=0)
    page2, more2 = tl.paginate(events, limit=2, offset=2)
    page3, more3 = tl.paginate(events, limit=2, offset=4)
    assert (len(page1), more1) == (2, True)
    assert (len(page2), more2) == (2, True)
    assert (len(page3), more3) == (1, False)
    assert page1 + page2 + page3 == ordered
