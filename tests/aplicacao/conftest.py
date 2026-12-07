from datetime import date

import pytest

from financas.adaptadores.sqlite.unidade_de_trabalho import FabricaSQLite
from financas.aplicacao.compromissos import ServicoCompromissos
from tests.fakes import FabricaMemoria, RelogioFixo


@pytest.fixture(params=["memoria", "sqlite"])
def fabrica(request, tmp_path):
    """Os casos de uso rodam contra o fake e contra o SQLite real."""
    if request.param == "memoria":
        return FabricaMemoria()
    return FabricaSQLite(tmp_path / "t.db")


@pytest.fixture
def relogio():
    return RelogioFixo(date(2026, 12, 7))


@pytest.fixture
def servico(fabrica, relogio):
    return ServicoCompromissos(fabrica, relogio)
