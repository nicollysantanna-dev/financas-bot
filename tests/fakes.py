"""Implementações em memória das portas, para testes rápidos.

Os testes de contrato (tests/contrato) garantem que elas se comportam como o SQLite.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from financas.dominio.auditoria import RegistroAuditoria
from financas.dominio.compromisso import Compromisso
from financas.dominio.ocorrencia import Ocorrencia

FUSO = ZoneInfo("America/Sao_Paulo")


class RelogioFixo:
    def __init__(self, hoje: date) -> None:
        self._hoje = hoje
        self._segundos = 0

    def hoje(self) -> date:
        return self._hoje

    def agora(self) -> datetime:
        # cada chamada avança 1s para preservar a ordem dos registros
        self._segundos += 1
        return datetime.combine(self._hoje, time(12, 0), FUSO) + timedelta(seconds=self._segundos)

    def avancar(self, dias: int) -> None:
        self._hoje += timedelta(days=dias)


@dataclass
class _Dados:
    compromissos: dict[str, Compromisso] = field(default_factory=dict)
    ocorrencias: dict[str, Ocorrencia] = field(default_factory=dict)
    auditoria: list[RegistroAuditoria] = field(default_factory=list)


class _RepoCompromissos:
    def __init__(self, dados: _Dados) -> None:
        self._d = dados

    def obter(self, id: str) -> Compromisso | None:
        return copy.deepcopy(self._d.compromissos.get(id))

    def listar_ativos(self) -> list[Compromisso]:
        return [copy.deepcopy(c) for c in self._d.compromissos.values() if c.ativo]

    def salvar(self, c: Compromisso) -> None:
        self._d.compromissos[c.id] = copy.deepcopy(c)


class _RepoOcorrencias:
    def __init__(self, dados: _Dados) -> None:
        self._d = dados

    def obter(self, id: str) -> Ocorrencia | None:
        return copy.deepcopy(self._d.ocorrencias.get(id))

    def listar_do_compromisso(self, compromisso_id: str) -> list[Ocorrencia]:
        return sorted(
            (
                copy.deepcopy(o)
                for o in self._d.ocorrencias.values()
                if o.compromisso_id == compromisso_id
            ),
            key=lambda o: o.vencimento,
        )

    def listar_pendentes(self) -> list[Ocorrencia]:
        return sorted(
            (copy.deepcopy(o) for o in self._d.ocorrencias.values() if o.pendente),
            key=lambda o: o.vencimento,
        )

    def salvar(self, o: Ocorrencia) -> None:
        for existente in self._d.ocorrencias.values():
            if (
                existente.id != o.id
                and existente.compromisso_id == o.compromisso_id
                and existente.vencimento == o.vencimento
            ):
                raise ValueError("ocorrência duplicada para o mesmo vencimento")
        self._d.ocorrencias[o.id] = copy.deepcopy(o)


class _RepoAuditoria:
    def __init__(self, dados: _Dados) -> None:
        self._d = dados

    def registrar(self, r: RegistroAuditoria) -> None:
        self._d.auditoria.append(r)

    def obter(self, id: str) -> RegistroAuditoria | None:
        return next((r for r in self._d.auditoria if r.id == id), None)

    def listar_recentes(self, limite: int) -> list[RegistroAuditoria]:
        return list(reversed(self._d.auditoria))[:limite]

    def listar_do_lote(self, lote_id: str) -> list[RegistroAuditoria]:
        return [r for r in self._d.auditoria if r.lote_id == lote_id]

    def foi_desfeito(self, id: str) -> bool:
        return any(r.desfaz_id == id for r in self._d.auditoria)


class UnidadeDeTrabalhoMemoria:
    def __init__(self, dados: _Dados) -> None:
        self._dados = dados
        self.compromissos = _RepoCompromissos(dados)
        self.ocorrencias = _RepoOcorrencias(dados)
        self.auditoria = _RepoAuditoria(dados)
        self._copia: _Dados | None = None

    def __enter__(self) -> UnidadeDeTrabalhoMemoria:
        self._copia = copy.deepcopy(self._dados)
        return self

    def __exit__(self, tipo, valor, rastro) -> None:
        if tipo is not None and self._copia is not None:
            self._dados.compromissos = self._copia.compromissos
            self._dados.ocorrencias = self._copia.ocorrencias
            self._dados.auditoria = self._copia.auditoria


class FabricaMemoria:
    def __init__(self) -> None:
        self.dados = _Dados()

    def __call__(self) -> UnidadeDeTrabalhoMemoria:
        return UnidadeDeTrabalhoMemoria(self.dados)


class InterpretadorFake:
    def __init__(self, resposta) -> None:
        self.resposta = resposta
        self.textos: list[str] = []

    def interpretar_compromisso(self, texto: str, hoje: date):
        self.textos.append(texto)
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta
