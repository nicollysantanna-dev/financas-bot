"""Portas (interfaces) que a aplicação usa. Os adaptadores as implementam."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Protocol, Self

from financas.aplicacao.propostas import PropostaCompromisso
from financas.dominio.auditoria import RegistroAuditoria
from financas.dominio.compromisso import Compromisso
from financas.dominio.ocorrencia import Ocorrencia


class Relogio(Protocol):
    def hoje(self) -> date: ...
    def agora(self) -> datetime: ...


class RepositorioCompromissos(Protocol):
    def obter(self, id: str) -> Compromisso | None: ...
    def listar_ativos(self) -> list[Compromisso]: ...
    def salvar(self, c: Compromisso) -> None: ...


class RepositorioOcorrencias(Protocol):
    def obter(self, id: str) -> Ocorrencia | None: ...
    def listar_do_compromisso(self, compromisso_id: str) -> list[Ocorrencia]: ...
    def listar_pendentes(self) -> list[Ocorrencia]: ...
    def salvar(self, o: Ocorrencia) -> None: ...


class RepositorioAuditoria(Protocol):
    def registrar(self, r: RegistroAuditoria) -> None: ...
    def obter(self, id: str) -> RegistroAuditoria | None: ...
    def listar_recentes(self, limite: int) -> list[RegistroAuditoria]: ...
    def listar_do_lote(self, lote_id: str) -> list[RegistroAuditoria]: ...
    def foi_desfeito(self, id: str) -> bool: ...


class UnidadeDeTrabalho(Protocol):
    """Transação: commit ao sair sem exceção, rollback com exceção."""

    compromissos: RepositorioCompromissos
    ocorrencias: RepositorioOcorrencias
    auditoria: RepositorioAuditoria

    def __enter__(self) -> Self: ...
    def __exit__(self, tipo, valor, rastro) -> None: ...


FabricaUoW = Callable[[], UnidadeDeTrabalho]


class InterpretadorIA(Protocol):
    def interpretar_compromisso(self, texto: str, hoje: date) -> PropostaCompromisso:
        """Levanta InterpretacaoFalhou quando não consegue."""
        ...
