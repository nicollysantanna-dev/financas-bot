from datetime import date

import pytest

from financas.dominio.erros import OcorrenciaCancelada, OcorrenciaJaPaga
from financas.dominio.ocorrencia import StatusOcorrencia
from tests.construtores import uma_ocorrencia


def test_atrasada_somente_pendente_apos_vencimento():
    o = uma_ocorrencia(vencimento=date(2026, 12, 10))
    assert not o.esta_atrasada(date(2026, 12, 10))
    assert o.esta_atrasada(date(2026, 12, 11))
    o.pagar(date(2026, 12, 11))
    assert not o.esta_atrasada(date(2026, 12, 12))
    assert o.status == StatusOcorrencia.PAGA and o.paga_em == date(2026, 12, 11)


def test_pagar_duas_vezes_falha():
    o = uma_ocorrencia()
    o.pagar(date(2026, 12, 7))
    with pytest.raises(OcorrenciaJaPaga):
        o.pagar(date(2026, 12, 8))


def test_pagar_cancelada_falha():
    with pytest.raises(OcorrenciaCancelada):
        uma_ocorrencia(status=StatusOcorrencia.CANCELADA).pagar(date(2026, 12, 7))
