"""Configuração lida de variáveis de ambiente."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import time
from pathlib import Path


class ConfigInvalida(Exception):
    pass


_OBRIGATORIAS = ("TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID", "ANTHROPIC_API_KEY")


@dataclass(frozen=True)
class Config:
    telegram_token: str
    chat_id: int
    anthropic_api_key: str
    caminho_banco: Path = Path("data/financas.db")
    pasta_backup: Path = Path("data/backups")
    hora_lembrete: time = time(9, 0)
    dias_antecedencia: int = 3
    modelo_ia: str = "claude-haiku-5-5"

    @classmethod
    def de_ambiente(cls, env: Mapping[str, str]) -> Config:
        problemas = [f"{chave} não definida" for chave in _OBRIGATORIAS if not env.get(chave)]
        extras: dict = {}

        chat_id = env.get("TELEGRAM_CHAT_ID")
        if chat_id and not re.fullmatch(r"-?\d+", chat_id.strip()):
            problemas.append("TELEGRAM_CHAT_ID precisa ser um número")

        if hora := env.get("HORA_LEMBRETE"):
            casamento = re.fullmatch(r"(\d{1,2}):(\d{2})", hora.strip())
            if casamento and int(casamento[1]) < 24 and int(casamento[2]) < 60:
                extras["hora_lembrete"] = time(int(casamento[1]), int(casamento[2]))
            else:
                problemas.append("HORA_LEMBRETE precisa estar no formato HH:MM")

        if dias := env.get("DIAS_ANTECEDENCIA"):
            if dias.strip().isdigit():
                extras["dias_antecedencia"] = int(dias)
            else:
                problemas.append("DIAS_ANTECEDENCIA precisa ser um número >= 0")

        if problemas:
            raise ConfigInvalida("Configuração inválida: " + "; ".join(problemas))

        for chave, campo in (("CAMINHO_BANCO", "caminho_banco"), ("PASTA_BACKUP", "pasta_backup")):
            if env.get(chave):
                extras[campo] = Path(env[chave])
        if env.get("MODELO_IA"):
            extras["modelo_ia"] = env["MODELO_IA"]
        return cls(
            telegram_token=env["TELEGRAM_TOKEN"],
            chat_id=int(env["TELEGRAM_CHAT_ID"]),
            anthropic_api_key=env["ANTHROPIC_API_KEY"],
            **extras,
        )
