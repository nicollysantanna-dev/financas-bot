"""Registro imutável de cada alteração de dados, base do /historico."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Origem(StrEnum):
    MANUAL = "manual"
    IA = "ia"
    LEMBRETE = "lembrete"
    DESFAZER = "desfazer"
    IMPORTACAO = "importacao"


class Entidade(StrEnum):
    COMPROMISSO = "compromisso"
    OCORRENCIA = "ocorrencia"


@dataclass(frozen=True)
class RegistroAuditoria:
    id: str
    momento: datetime
    origem: Origem
    entidade: Entidade
    entidade_id: str
    antes: dict | None  # None = criação
    depois: dict | None
    descricao: str
    lote_id: str | None = None
    desfaz_id: str | None = None
