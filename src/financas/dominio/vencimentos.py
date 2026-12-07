"""Cálculo de datas de vencimento mensais."""

import calendar
from datetime import date


def data_vencimento(ano: int, mes: int, dia: int) -> date:
    """Data do vencimento no mês; dias 29–31 caem no último dia em meses curtos."""
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    return date(ano, mes, min(dia, ultimo_dia))


def _somar_meses(ano: int, mes: int, meses: int) -> tuple[int, int]:
    indice = ano * 12 + (mes - 1) + meses
    return indice // 12, indice % 12 + 1


def proximos_vencimentos(dia: int, hoje: date, meses: int) -> list[date]:
    """`meses` datas mensais consecutivas, começando pelo primeiro vencimento >= hoje."""
    ano, mes = hoje.year, hoje.month
    if data_vencimento(ano, mes, dia) < hoje:
        ano, mes = _somar_meses(ano, mes, 1)
    datas = []
    for deslocamento in range(meses):
        a, m = _somar_meses(ano, mes, deslocamento)
        datas.append(data_vencimento(a, m, dia))
    return datas
