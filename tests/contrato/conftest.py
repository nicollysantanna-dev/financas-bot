import pytest

from financas.adaptadores.sqlite.unidade_de_trabalho import FabricaSQLite
from tests.fakes import FabricaMemoria


@pytest.fixture(params=["memoria", "sqlite"])
def fabrica(request, tmp_path):
    if request.param == "memoria":
        return FabricaMemoria()
    return FabricaSQLite(tmp_path / "t.db")
