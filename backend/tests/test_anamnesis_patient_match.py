"""Regra estrita de dona da ficha solta: telefone já filtrou; o primeiro nome decide."""

import uuid

from app.domain.anamnesis.patient_match import PatientCandidate, pick_patient

A, B = uuid.uuid4(), uuid.uuid4()


def test_uma_cliente_com_o_mesmo_nome_liga() -> None:
    assert pick_patient("maria clara souza", [PatientCandidate(A, "Maria Clara")]) == A


def test_acento_e_maiuscula_nao_atrapalham() -> None:
    assert pick_patient("JOSÉ", [PatientCandidate(A, "Jose Silva")]) == A


def test_mae_e_filha_no_mesmo_celular_se_separam_pelo_nome() -> None:
    same_phone = [PatientCandidate(A, "Ana Paula"), PatientCandidate(B, "Beatriz")]
    assert pick_patient("Beatriz Lima", same_phone) == B


def test_duas_com_o_mesmo_primeiro_nome_ficam_soltas() -> None:
    same_phone = [PatientCandidate(A, "Ana Paula"), PatientCandidate(B, "Ana Clara")]
    assert pick_patient("Ana", same_phone) is None


def test_nome_diferente_ou_vazio_nao_liga() -> None:
    assert pick_patient("Carla", [PatientCandidate(A, "Maria")]) is None
    assert pick_patient("", [PatientCandidate(A, "Maria")]) is None
    assert pick_patient("Maria", []) is None
