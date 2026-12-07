from datetime import date

import pytest

from financas.aplicacao.compromissos import ServicoCompromissos
from tests.fakes import FabricaMemoria, RelogioFixo


@pytest.fixture
def fabrica():
    return FabricaMemoria()


@pytest.fixture
def relogio():
    return RelogioFixo(date(2026, 12, 7))


@pytest.fixture
def servico(fabrica, relogio):
    return ServicoCompromissos(fabrica, relogio)
