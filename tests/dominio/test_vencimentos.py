from datetime import date

from financas.dominio.vencimentos import data_vencimento, proximos_vencimentos


def test_data_vencimento_limita_ao_fim_do_mes():
    assert data_vencimento(2027, 2, 31) == date(2027, 2, 28)
    assert data_vencimento(2028, 2, 30) == date(2028, 2, 29)
    assert data_vencimento(2027, 4, 31) == date(2027, 4, 30)


def test_proximos_vencimentos_inclui_hoje():
    assert proximos_vencimentos(7, date(2026, 12, 7), 3) == [
        date(2026, 12, 7),
        date(2027, 1, 7),
        date(2027, 2, 7),
    ]


def test_proximos_vencimentos_pula_dia_ja_passado_e_vira_o_ano():
    assert proximos_vencimentos(5, date(2026, 12, 7), 3) == [
        date(2027, 1, 5),
        date(2027, 2, 5),
        date(2027, 3, 5),
    ]


def test_proximos_vencimentos_dia_31_em_meses_curtos():
    assert proximos_vencimentos(31, date(2027, 1, 31), 3) == [
        date(2027, 1, 31),
        date(2027, 2, 28),
        date(2027, 3, 31),
    ]
