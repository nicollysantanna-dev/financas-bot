import pytest

from financas.aplicacao.erros import NaoEncontrado
from financas.dominio.auditoria import Origem
from financas.dominio.erros import CompromissoInvalido
from financas.dominio.ocorrencia import StatusOcorrencia
from financas.dominio.serializacao import compromisso_para_dict
from tests.construtores import uma_proposta


def test_cadastrar_grava_audita_e_gera_ocorrencias(servico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    with fabrica() as uow:
        assert uow.compromissos.obter(c.id) == c
        [r] = uow.auditoria.listar_recentes(10)
        assert r.antes is None and r.depois == compromisso_para_dict(c)
        assert r.origem == Origem.MANUAL and r.entidade_id == c.id
        assert r.descricao == "Cadastrou: Aluguel (Imobiliária)"
        assert len(uow.ocorrencias.listar_do_compromisso(c.id)) == 3


def test_editar_registra_antes_e_depois(servico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    editado = servico.editar(c.id, "valor_parcela", "1.600", Origem.MANUAL)
    assert editado.valor_parcela.centavos == 160_000
    with fabrica() as uow:
        r = uow.auditoria.listar_recentes(1)[0]
        assert r.antes["valor_parcela"] == 150_000 and r.depois["valor_parcela"] == 160_000
        assert "R$ 1.500,00 → R$ 1.600,00" in r.descricao
        assert all(o.valor.centavos == 160_000
                   for o in uow.ocorrencias.listar_do_compromisso(c.id))


def test_editar_saldo_quitacao_atualiza_data(servico, relogio):
    from financas.dominio.compromisso import TipoCompromisso

    c = servico.cadastrar(uma_proposta(tipo=TipoCompromisso.EMPRESTIMO, parcelas_total=48,
                                       parcelas_restantes=30), Origem.MANUAL)
    editado = servico.editar(c.id, "saldo_quitacao", "21.000", Origem.MANUAL)
    assert editado.saldo_quitacao.centavos == 2_100_000
    assert editado.saldo_quitacao_em == relogio.hoje()


def test_editar_campo_invalido_nao_grava_nada(servico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    with pytest.raises(CompromissoInvalido):
        servico.editar(c.id, "dia_vencimento", "40", Origem.MANUAL)
    with fabrica() as uow:
        assert len(uow.auditoria.listar_recentes(10)) == 1
        assert uow.compromissos.obter(c.id).dia_vencimento == 10


def test_editar_inexistente(servico):
    with pytest.raises(NaoEncontrado):
        servico.editar("nao-existe", "descricao", "x", Origem.MANUAL)


def test_encerrar(servico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    encerrado = servico.encerrar(c.id, Origem.MANUAL)
    assert encerrado.ativo is False
    with fabrica() as uow:
        assert uow.compromissos.listar_ativos() == []
        assert {o.status for o in uow.ocorrencias.listar_do_compromisso(c.id)} == {
            StatusOcorrencia.CANCELADA}
        assert uow.auditoria.listar_recentes(1)[0].descricao == "Encerrou: Aluguel"
