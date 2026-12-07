import pytest

from financas.aplicacao.erros import ConflitoAoDesfazer, JaDesfeito, NaoEncontrado
from financas.aplicacao.historico import ServicoHistorico
from financas.dominio.auditoria import Origem
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ocorrencia import StatusOcorrencia
from tests.construtores import uma_proposta


@pytest.fixture
def historico(fabrica, relogio):
    return ServicoHistorico(fabrica, relogio)


def _obter(fabrica, cid):
    with fabrica() as uow:
        return uow.compromissos.obter(cid)


def _ultimo_alvo(historico):
    return historico.listar(1)[0].alvo_id


def test_desfazer_edicao_restaura_valor(servico, historico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    servico.editar(c.id, "valor_parcela", "1.600", Origem.MANUAL)
    descricao = historico.desfazer(_ultimo_alvo(historico))
    assert "R$ 1.500,00 → R$ 1.600,00" in descricao
    assert _obter(fabrica, c.id).valor_parcela == Dinheiro(150_000)
    with fabrica() as uow:
        assert all(
            o.valor == Dinheiro(150_000)
            for o in uow.ocorrencias.listar_do_compromisso(c.id)
            if o.pendente
        )


def test_desfazer_pagamento_volta_parcela_e_status(servico, historico, fabrica):
    c = servico.cadastrar(
        uma_proposta(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=10, parcelas_restantes=3),
        Origem.MANUAL,
    )
    with fabrica() as uow:
        oc = uow.ocorrencias.listar_do_compromisso(c.id)[0]
    servico.pagar(oc.id, Origem.LEMBRETE)
    historico.desfazer(_ultimo_alvo(historico))
    assert _obter(fabrica, c.id).parcelas_restantes == 3
    with fabrica() as uow:
        assert uow.ocorrencias.obter(oc.id).status == StatusOcorrencia.PENDENTE
        pendentes = [o for o in uow.ocorrencias.listar_do_compromisso(c.id) if o.pendente]
        assert len(pendentes) == 3


def test_desfazer_cadastro_encerra_e_cancela_ocorrencias(servico, historico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.IA)
    historico.desfazer(_ultimo_alvo(historico))
    assert _obter(fabrica, c.id).ativo is False
    with fabrica() as uow:
        assert not [o for o in uow.ocorrencias.listar_do_compromisso(c.id) if o.pendente]


def test_desfazer_duas_vezes(servico, historico):
    servico.cadastrar(uma_proposta(), Origem.MANUAL)
    alvo = _ultimo_alvo(historico)
    historico.desfazer(alvo)
    with pytest.raises(JaDesfeito):
        historico.desfazer(alvo)


def test_desfazer_inexistente(historico):
    with pytest.raises(NaoEncontrado):
        historico.desfazer("nada")


def test_desfazer_com_alteracao_posterior_recusa_sem_mudar_nada(servico, historico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    servico.editar(c.id, "valor_parcela", "1.600", Origem.MANUAL)
    primeira_edicao = _ultimo_alvo(historico)
    servico.editar(c.id, "valor_parcela", "1.700", Origem.MANUAL)
    with fabrica() as uow:
        registros = len(uow.auditoria.listar_recentes(100))
    with pytest.raises(ConflitoAoDesfazer) as erro:
        historico.desfazer(primeira_edicao)
    assert "alterado depois" in str(erro.value)
    assert _obter(fabrica, c.id).valor_parcela == Dinheiro(170_000)
    with fabrica() as uow:
        assert len(uow.auditoria.listar_recentes(100)) == registros


def test_desfazer_o_desfazer(servico, historico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    servico.editar(c.id, "valor_parcela", "1.600", Origem.MANUAL)
    historico.desfazer(_ultimo_alvo(historico))
    historico.desfazer(_ultimo_alvo(historico))
    assert _obter(fabrica, c.id).valor_parcela == Dinheiro(160_000)


def test_lembrete_enviado_nao_bloqueia_desfazer_pagamento(servico, historico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    with fabrica() as uow:
        oc = uow.ocorrencias.listar_do_compromisso(c.id)[0]
    servico.pagar(oc.id, Origem.LEMBRETE)
    with fabrica() as uow:
        paga = uow.ocorrencias.obter(oc.id)
        paga.lembrete_enviado_em = paga.paga_em
        uow.ocorrencias.salvar(paga)
    historico.desfazer(_ultimo_alvo(historico))
    with fabrica() as uow:
        assert uow.ocorrencias.obter(oc.id).status == StatusOcorrencia.PENDENTE


def test_listar_agrupa_lote_e_marca_desfeitos(servico, historico, fabrica):
    c = servico.cadastrar(
        uma_proposta(
            tipo=TipoCompromisso.PARCELAMENTO,
            descricao="Geladeira",
            parcelas_total=10,
            parcelas_restantes=3,
        ),
        Origem.MANUAL,
    )
    with fabrica() as uow:
        oc = uow.ocorrencias.listar_do_compromisso(c.id)[0]
    servico.pagar(oc.id, Origem.LEMBRETE)
    itens = historico.listar(10)
    assert len(itens) == 2  # pagamento (lote com 2 registros) + cadastro
    assert itens[0].descricao.startswith("Pagou: Geladeira") and itens[0].origem == Origem.LEMBRETE
    historico.desfazer(itens[0].alvo_id)
    itens = historico.listar(10)
    assert itens[0].descricao.startswith("Desfez: Pagou: Geladeira")
    assert itens[1].desfeito is True and itens[2].desfeito is False
