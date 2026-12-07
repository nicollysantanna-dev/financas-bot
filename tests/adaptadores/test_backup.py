import sqlite3
from datetime import date, timedelta

from financas.adaptadores.sqlite.backup import fazer_backup
from financas.adaptadores.sqlite.unidade_de_trabalho import FabricaSQLite
from tests.construtores import um_compromisso


def _banco(tmp_path):
    fabrica = FabricaSQLite(tmp_path / "f.db")
    with fabrica() as uow:
        uow.compromissos.salvar(um_compromisso())
    return fabrica.caminho


def test_backup_copia_dados(tmp_path):
    destino = fazer_backup(_banco(tmp_path), tmp_path / "bk", date(2026, 12, 7))
    assert destino.name == "financas-2026-12-07.db"
    conexao = sqlite3.connect(destino)
    assert conexao.execute("SELECT descricao FROM compromissos").fetchone() == ("Aluguel",)


def test_backup_mantem_apenas_14(tmp_path):
    origem, pasta = _banco(tmp_path), tmp_path / "bk"
    inicio = date(2026, 12, 1)
    for dia in range(16):
        fazer_backup(origem, pasta, inicio + timedelta(days=dia))
    nomes = sorted(p.name for p in pasta.iterdir())
    assert len(nomes) == 14
    assert nomes[0] == "financas-2026-12-03.db" and nomes[-1] == "financas-2026-12-16.db"


def test_backup_mesmo_dia_sobrescreve(tmp_path):
    origem, pasta = _banco(tmp_path), tmp_path / "bk"
    fazer_backup(origem, pasta, date(2026, 12, 7))
    fazer_backup(origem, pasta, date(2026, 12, 7))
    assert [p.name for p in pasta.iterdir()] == ["financas-2026-12-07.db"]
