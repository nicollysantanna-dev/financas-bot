"""O fake em memória e o SQLite precisam se comportar igual."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from financas.dominio.auditoria import Entidade, Origem, RegistroAuditoria
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ocorrencia import StatusOcorrencia
from tests.construtores import um_compromisso, uma_ocorrencia

FUSO = ZoneInfo("America/Sao_Paulo")


def _registro(id, minuto, lote_id=None, desfaz_id=None):
    return RegistroAuditoria(
        id=id,
        momento=datetime(2026, 12, 7, 12, minuto, tzinfo=FUSO),
        origem=Origem.MANUAL,
        entidade=Entidade.COMPROMISSO,
        entidade_id="c1",
        antes=None,
        depois={"x": 1, "data": "2026-12-07"},
        descricao=f"r{id}",
        lote_id=lote_id,
        desfaz_id=desfaz_id,
    )


def test_compromisso_salvar_obter_e_upsert(fabrica):
    c = um_compromisso(
        tipo=TipoCompromisso.EMPRESTIMO,
        parcelas_total=48,
        parcelas_restantes=30,
        saldo_quitacao=Dinheiro(2_100_000),
        saldo_quitacao_em=date(2026, 12, 1),
    )
    with fabrica() as uow:
        uow.compromissos.salvar(c)
    with fabrica() as uow:
        assert uow.compromissos.obter("c1") == c
        assert uow.compromissos.obter("nada") is None
    c.descricao = "Carro"
    with fabrica() as uow:
        uow.compromissos.salvar(c)
    with fabrica() as uow:
        assert uow.compromissos.obter("c1").descricao == "Carro"


def test_objeto_obtido_nao_muda_sem_salvar(fabrica):
    with fabrica() as uow:
        uow.compromissos.salvar(um_compromisso())
    with fabrica() as uow:
        uow.compromissos.obter("c1").descricao = "Mudado"
    with fabrica() as uow:
        assert uow.compromissos.obter("c1").descricao == "Aluguel"


def test_listar_ativos_exclui_inativos(fabrica):
    with fabrica() as uow:
        uow.compromissos.salvar(um_compromisso(id="a"))
        uow.compromissos.salvar(um_compromisso(id="b", ativo=False))
    with fabrica() as uow:
        assert [c.id for c in uow.compromissos.listar_ativos()] == ["a"]


def test_ocorrencias(fabrica):
    with fabrica() as uow:
        uow.compromissos.salvar(um_compromisso())
        uow.ocorrencias.salvar(uma_ocorrencia(id="o2", vencimento=date(2027, 1, 10)))
        uow.ocorrencias.salvar(
            uma_ocorrencia(
                id="o1",
                vencimento=date(2026, 12, 10),
                estimado=True,
                lembrete_enviado_em=date(2026, 12, 7),
            )
        )
        uow.ocorrencias.salvar(
            uma_ocorrencia(
                id="o3",
                vencimento=date(2027, 2, 10),
                status=StatusOcorrencia.PAGA,
                paga_em=date(2026, 12, 7),
            )
        )
    with fabrica() as uow:
        assert [o.id for o in uow.ocorrencias.listar_do_compromisso("c1")] == ["o1", "o2", "o3"]
        assert [o.id for o in uow.ocorrencias.listar_pendentes()] == ["o1", "o2"]
        o1 = uow.ocorrencias.obter("o1")
        assert o1.estimado and o1.lembrete_enviado_em == date(2026, 12, 7)
        assert uow.ocorrencias.obter("o3").paga_em == date(2026, 12, 7)
        o1.status = StatusOcorrencia.CANCELADA
        uow.ocorrencias.salvar(o1)
    with fabrica() as uow:
        assert uow.ocorrencias.obter("o1").status == StatusOcorrencia.CANCELADA


def test_ocorrencia_duplicada_no_mesmo_vencimento_falha(fabrica):
    with pytest.raises(Exception):  # noqa: B017 - cada adaptador levanta seu tipo
        with fabrica() as uow:
            uow.compromissos.salvar(um_compromisso())
            uow.ocorrencias.salvar(uma_ocorrencia(id="a"))
            uow.ocorrencias.salvar(uma_ocorrencia(id="b"))


def test_auditoria(fabrica):
    with fabrica() as uow:
        uow.auditoria.registrar(_registro("1", 1))
        uow.auditoria.registrar(_registro("2", 2, lote_id="L"))
        uow.auditoria.registrar(_registro("3", 3, lote_id="L"))
        uow.auditoria.registrar(_registro("4", 4, desfaz_id="1"))
    with fabrica() as uow:
        assert [r.id for r in uow.auditoria.listar_recentes(3)] == ["4", "3", "2"]
        assert [r.id for r in uow.auditoria.listar_do_lote("L")] == ["2", "3"]
        assert uow.auditoria.foi_desfeito("1") and not uow.auditoria.foi_desfeito("2")
        assert uow.auditoria.obter("2") == _registro("2", 2, lote_id="L")
        assert uow.auditoria.obter("x") is None


def test_rollback_em_excecao(fabrica):
    with pytest.raises(RuntimeError):
        with fabrica() as uow:
            uow.compromissos.salvar(um_compromisso())
            uow.auditoria.registrar(_registro("1", 1))
            raise RuntimeError("falhou")
    with fabrica() as uow:
        assert uow.compromissos.obter("c1") is None
        assert uow.auditoria.listar_recentes(10) == []


def test_sqlite_trava_escrita_desde_o_inicio_da_transacao(tmp_path):
    """Leituras e escritas da mesma UoW ficam na mesma transação (sem escrita perdida)."""
    import sqlite3

    from financas.adaptadores.sqlite.unidade_de_trabalho import FabricaSQLite

    fabrica = FabricaSQLite(tmp_path / "t.db")
    with fabrica() as uow:
        uow.compromissos.obter("x")  # só leitura até aqui
        outra = sqlite3.connect(tmp_path / "t.db", timeout=0)
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            outra.execute("BEGIN IMMEDIATE")
        outra.close()
