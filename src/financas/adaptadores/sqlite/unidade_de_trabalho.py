"""Implementação SQLite das portas de persistência."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

from financas.adaptadores.sqlite.conexao import abrir_conexao, aplicar_migracoes
from financas.dominio.auditoria import Entidade, Origem, RegistroAuditoria
from financas.dominio.compromisso import Compromisso, TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ocorrencia import Ocorrencia, StatusOcorrencia


def _data(valor: date | None) -> str | None:
    return valor.isoformat() if valor else None


def _de_data(valor: str | None) -> date | None:
    return date.fromisoformat(valor) if valor else None


def _json(valor: dict | None) -> str | None:
    return json.dumps(valor) if valor is not None else None


def _de_json(valor: str | None) -> dict | None:
    return json.loads(valor) if valor is not None else None


class RepositorioCompromissosSQLite:
    def __init__(self, conexao: sqlite3.Connection) -> None:
        self._c = conexao

    @staticmethod
    def _de_linha(l: sqlite3.Row) -> Compromisso:  # noqa: E741
        return Compromisso(
            id=l["id"],
            descricao=l["descricao"],
            credor=l["credor"],
            tipo=TipoCompromisso(l["tipo"]),
            valor_parcela=Dinheiro(l["valor_parcela_centavos"]),
            dia_vencimento=l["dia_vencimento"],
            parcelas_total=l["parcelas_total"],
            parcelas_restantes=l["parcelas_restantes"],
            saldo_quitacao=(
                Dinheiro(l["saldo_quitacao_centavos"])
                if l["saldo_quitacao_centavos"] is not None
                else None
            ),
            saldo_quitacao_em=_de_data(l["saldo_quitacao_em"]),
            ativo=bool(l["ativo"]),
        )

    def obter(self, id: str) -> Compromisso | None:
        linha = self._c.execute("SELECT * FROM compromissos WHERE id = ?", (id,)).fetchone()
        return self._de_linha(linha) if linha else None

    def listar_ativos(self) -> list[Compromisso]:
        linhas = self._c.execute("SELECT * FROM compromissos WHERE ativo = 1 ORDER BY rowid")
        return [self._de_linha(linha) for linha in linhas]

    def salvar(self, c: Compromisso) -> None:
        self._c.execute(
            """INSERT INTO compromissos (id, descricao, credor, tipo, valor_parcela_centavos,
                   dia_vencimento, parcelas_total, parcelas_restantes, saldo_quitacao_centavos,
                   saldo_quitacao_em, ativo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET descricao=excluded.descricao,
                   credor=excluded.credor, tipo=excluded.tipo,
                   valor_parcela_centavos=excluded.valor_parcela_centavos,
                   dia_vencimento=excluded.dia_vencimento,
                   parcelas_total=excluded.parcelas_total,
                   parcelas_restantes=excluded.parcelas_restantes,
                   saldo_quitacao_centavos=excluded.saldo_quitacao_centavos,
                   saldo_quitacao_em=excluded.saldo_quitacao_em, ativo=excluded.ativo""",
            (
                c.id,
                c.descricao,
                c.credor,
                c.tipo.value,
                c.valor_parcela.centavos,
                c.dia_vencimento,
                c.parcelas_total,
                c.parcelas_restantes,
                c.saldo_quitacao.centavos if c.saldo_quitacao is not None else None,
                _data(c.saldo_quitacao_em),
                int(c.ativo),
            ),
        )


class RepositorioOcorrenciasSQLite:
    def __init__(self, conexao: sqlite3.Connection) -> None:
        self._c = conexao

    @staticmethod
    def _de_linha(l: sqlite3.Row) -> Ocorrencia:  # noqa: E741
        return Ocorrencia(
            id=l["id"],
            compromisso_id=l["compromisso_id"],
            vencimento=date.fromisoformat(l["vencimento"]),
            valor=Dinheiro(l["valor_centavos"]),
            estimado=bool(l["estimado"]),
            status=StatusOcorrencia(l["status"]),
            paga_em=_de_data(l["paga_em"]),
            lembrete_enviado_em=_de_data(l["lembrete_enviado_em"]),
        )

    def obter(self, id: str) -> Ocorrencia | None:
        linha = self._c.execute("SELECT * FROM ocorrencias WHERE id = ?", (id,)).fetchone()
        return self._de_linha(linha) if linha else None

    def listar_do_compromisso(self, compromisso_id: str) -> list[Ocorrencia]:
        linhas = self._c.execute(
            "SELECT * FROM ocorrencias WHERE compromisso_id = ? ORDER BY vencimento",
            (compromisso_id,),
        )
        return [self._de_linha(linha) for linha in linhas]

    def listar_pendentes(self) -> list[Ocorrencia]:
        linhas = self._c.execute(
            "SELECT * FROM ocorrencias WHERE status = ? ORDER BY vencimento",
            (StatusOcorrencia.PENDENTE.value,),
        )
        return [self._de_linha(linha) for linha in linhas]

    def salvar(self, o: Ocorrencia) -> None:
        self._c.execute(
            """INSERT INTO ocorrencias (id, compromisso_id, vencimento, valor_centavos, estimado,
                   status, paga_em, lembrete_enviado_em)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET vencimento=excluded.vencimento,
                   valor_centavos=excluded.valor_centavos, estimado=excluded.estimado,
                   status=excluded.status, paga_em=excluded.paga_em,
                   lembrete_enviado_em=excluded.lembrete_enviado_em""",
            (
                o.id,
                o.compromisso_id,
                o.vencimento.isoformat(),
                o.valor.centavos,
                int(o.estimado),
                o.status.value,
                _data(o.paga_em),
                _data(o.lembrete_enviado_em),
            ),
        )


class RepositorioAuditoriaSQLite:
    def __init__(self, conexao: sqlite3.Connection) -> None:
        self._c = conexao

    @staticmethod
    def _de_linha(l: sqlite3.Row) -> RegistroAuditoria:  # noqa: E741
        return RegistroAuditoria(
            id=l["id"],
            momento=datetime.fromisoformat(l["momento"]),
            origem=Origem(l["origem"]),
            entidade=Entidade(l["entidade"]),
            entidade_id=l["entidade_id"],
            antes=_de_json(l["antes_json"]),
            depois=_de_json(l["depois_json"]),
            descricao=l["descricao"],
            lote_id=l["lote_id"],
            desfaz_id=l["desfaz_id"],
        )

    def registrar(self, r: RegistroAuditoria) -> None:
        self._c.execute(
            """INSERT INTO auditoria (id, momento, origem, entidade, entidade_id, antes_json,
                   depois_json, descricao, lote_id, desfaz_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                r.id,
                r.momento.isoformat(),
                r.origem.value,
                r.entidade.value,
                r.entidade_id,
                _json(r.antes),
                _json(r.depois),
                r.descricao,
                r.lote_id,
                r.desfaz_id,
            ),
        )

    def obter(self, id: str) -> RegistroAuditoria | None:
        linha = self._c.execute("SELECT * FROM auditoria WHERE id = ?", (id,)).fetchone()
        return self._de_linha(linha) if linha else None

    def listar_recentes(self, limite: int) -> list[RegistroAuditoria]:
        linhas = self._c.execute("SELECT * FROM auditoria ORDER BY seq DESC LIMIT ?", (limite,))
        return [self._de_linha(linha) for linha in linhas]

    def listar_do_lote(self, lote_id: str) -> list[RegistroAuditoria]:
        linhas = self._c.execute(
            "SELECT * FROM auditoria WHERE lote_id = ? ORDER BY seq", (lote_id,)
        )
        return [self._de_linha(linha) for linha in linhas]

    def foi_desfeito(self, id: str) -> bool:
        linha = self._c.execute("SELECT 1 FROM auditoria WHERE desfaz_id = ? LIMIT 1", (id,))
        return linha.fetchone() is not None


class UnidadeDeTrabalhoSQLite:
    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho
        self._conexao: sqlite3.Connection | None = None

    def __enter__(self) -> UnidadeDeTrabalhoSQLite:
        self._conexao = abrir_conexao(self._caminho)
        # Trava de escrita desde o início: o job diário e os botões rodam em paralelo, e uma
        # leitura fora da transação poderia sobrescrever um "pago" com um "pendente" antigo.
        self._conexao.isolation_level = None
        self._conexao.execute("BEGIN IMMEDIATE")
        self.compromissos = RepositorioCompromissosSQLite(self._conexao)
        self.ocorrencias = RepositorioOcorrenciasSQLite(self._conexao)
        self.auditoria = RepositorioAuditoriaSQLite(self._conexao)
        return self

    def __exit__(self, tipo, valor, rastro) -> None:
        assert self._conexao is not None
        try:
            if tipo is None:
                self._conexao.execute("COMMIT")
            else:
                self._conexao.execute("ROLLBACK")
        finally:
            self._conexao.close()
            self._conexao = None


class FabricaSQLite:
    def __init__(self, caminho: Path) -> None:
        self.caminho = Path(caminho)
        conexao = abrir_conexao(self.caminho)
        try:
            aplicar_migracoes(conexao)
        finally:
            conexao.close()

    def __call__(self) -> UnidadeDeTrabalhoSQLite:
        return UnidadeDeTrabalhoSQLite(self.caminho)
