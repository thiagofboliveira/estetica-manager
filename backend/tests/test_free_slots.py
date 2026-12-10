"""Épico A — "Modo Ocupado" (free slots). PURO, sem I/O nem banco."""

from datetime import time

from app.domain.agenda.free_slots import Occupied, WorkWindow, compute_free_slots


def test_dia_totalmente_vazio_gera_slots_cobrindo_toda_a_janela():
    window = WorkWindow(
        start=time(8, 0), end=time(9, 0), slot_minutes=30, buffer_minutes=0
    )

    slots = compute_free_slots(occupied=[], window=window)

    assert slots == [time(8, 0), time(8, 30)]


def test_compromisso_ocupado_remove_o_slot_correspondente():
    window = WorkWindow(
        start=time(8, 0), end=time(9, 0), slot_minutes=30, buffer_minutes=0
    )

    slots = compute_free_slots(occupied=[Occupied(start=time(8, 0))], window=window)

    assert slots == [time(8, 30)]


def test_buffer_bloqueia_slots_antes_e_depois_do_compromisso():
    window = WorkWindow(
        start=time(8, 0), end=time(10, 0), slot_minutes=30, buffer_minutes=15
    )

    # Compromisso 9h-9h30 (duração = slot_minutes). Com 15min de buffer
    # de cada lado, o intervalo bloqueado é 8h45-9h45: o slot 8h30-9h00
    # (sobrepõe a partir de 8h45) e o slot 9h30-10h00 (começa dentro do
    # bloqueio, até 9h45) ficam indisponíveis. Só sobra 8h00.
    slots = compute_free_slots(occupied=[Occupied(start=time(9, 0))], window=window)

    assert slots == [time(8, 0)]


def test_varios_compromissos_bloqueiam_seus_proprios_intervalos():
    window = WorkWindow(
        start=time(8, 0), end=time(10, 0), slot_minutes=30, buffer_minutes=0
    )

    slots = compute_free_slots(
        occupied=[Occupied(start=time(8, 0)), Occupied(start=time(9, 30))],
        window=window,
    )

    assert slots == [time(8, 30), time(9, 0)]


def test_janela_menor_que_um_slot_nao_gera_nenhum_horario():
    window = WorkWindow(
        start=time(8, 0), end=time(8, 15), slot_minutes=30, buffer_minutes=0
    )

    slots = compute_free_slots(occupied=[], window=window)

    assert slots == []


def test_drop_past_slots_so_afeta_hoje() -> None:
    from datetime import date, datetime

    from app.domain.agenda.free_slots import drop_past_slots

    slots = [time(8), time(10), time(14), time(18)]
    agora = datetime(2026, 12, 10, 14, 0)  # 14h exato: o horário das 14h já começou

    assert drop_past_slots(slots, day=date(2026, 12, 10), now_local=agora) == [time(18)]
    assert drop_past_slots(slots, day=date(2026, 12, 11), now_local=agora) == slots
    assert drop_past_slots(slots, day=date(2026, 12, 9), now_local=agora) == []


def test_duracao_do_procedimento_so_oferece_onde_cabe() -> None:
    window = WorkWindow(start=time(8), end=time(12), slot_minutes=30, buffer_minutes=0)
    # Compromisso das 09:00 que dura 90 min ocupa até 10:30.
    occupied = [Occupied(start=time(9), minutes=90)]

    padrao = compute_free_slots(occupied=occupied, window=window)
    assert time(9) not in padrao and time(10) not in padrao  # ocupado de verdade

    # Para encaixar 60 min: 08:30 invade o das 09:00; 11:30 estoura o expediente.
    sessenta = compute_free_slots(occupied=occupied, window=window, duration_minutes=60)
    assert sessenta == [time(8), time(10, 30), time(11)]


def test_duracao_maior_que_o_expediente_nao_oferece_nada() -> None:
    window = WorkWindow(start=time(8), end=time(12), slot_minutes=30, buffer_minutes=0)
    assert compute_free_slots(occupied=[], window=window, duration_minutes=300) == []


def test_sem_duracao_o_comportamento_antigo_continua() -> None:
    window = WorkWindow(start=time(8), end=time(10), slot_minutes=30, buffer_minutes=0)
    assert compute_free_slots(occupied=[], window=window) == [
        time(8),
        time(8, 30),
        time(9),
        time(9, 30),
    ]


def test_intervalo_bloqueado_remove_so_o_que_toca_nele() -> None:
    from app.domain.agenda.free_slots import Blocked

    window = WorkWindow(start=time(8), end=time(14), slot_minutes=60, buffer_minutes=0)
    almoco = [Blocked(start=time(12), end=time(13))]
    assert compute_free_slots(occupied=[], window=window, blocked=almoco) == [
        time(8),
        time(9),
        time(10),
        time(11),
        time(13),
    ]


def test_bloqueio_nao_tem_buffer() -> None:
    from app.domain.agenda.free_slots import Blocked

    window = WorkWindow(start=time(8), end=time(11), slot_minutes=60, buffer_minutes=30)
    # O buffer vale para compromissos, não para o bloqueio: 08:00 e 10:00 continuam livres.
    slots = compute_free_slots(
        occupied=[], window=window, blocked=[Blocked(start=time(9), end=time(10))]
    )
    assert slots == [time(8), time(10)]
