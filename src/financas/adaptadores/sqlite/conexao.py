import sqlite3
from pathlib import Path

PASTA_MIGRACOES = Path(__file__).parent / "migracoes"


def abrir_conexao(caminho: Path) -> sqlite3.Connection:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    conexao.execute("PRAGMA journal_mode = WAL")
    return conexao


def aplicar_migracoes(conexao: sqlite3.Connection) -> int:
    """Aplica em ordem as migrações ainda não aplicadas. Devolve a versão atual."""
    conexao.execute("CREATE TABLE IF NOT EXISTS versao_esquema (versao INTEGER NOT NULL)")
    linha = conexao.execute("SELECT MAX(versao) FROM versao_esquema").fetchone()
    atual = linha[0] or 0
    for arquivo in sorted(PASTA_MIGRACOES.glob("*.sql")):
        versao = int(arquivo.name.split("_", 1)[0])
        if versao <= atual:
            continue
        with conexao:
            conexao.executescript(
                f"BEGIN;\n{arquivo.read_text()}\n"
                f"INSERT INTO versao_esquema (versao) VALUES ({versao});\nCOMMIT;"
            )
        atual = versao
    return atual
