"""Backup diário do banco SQLite, com retenção."""

import sqlite3
from datetime import date
from pathlib import Path

PREFIXO = "financas-"


def fazer_backup(origem: Path, pasta: Path, hoje: date, manter: int = 14) -> Path:
    """Copia o banco com a API de backup do SQLite (segura com o banco em uso)."""
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{PREFIXO}{hoje.isoformat()}.db"
    temporario = destino.with_suffix(".tmp")
    fonte = sqlite3.connect(origem)
    alvo = sqlite3.connect(temporario)
    try:
        with alvo:
            fonte.backup(alvo)
    finally:
        alvo.close()
        fonte.close()
    temporario.replace(destino)

    backups = sorted(pasta.glob(f"{PREFIXO}*.db"))
    for antigo in backups[:-manter] if manter > 0 else []:
        antigo.unlink()
    return destino
