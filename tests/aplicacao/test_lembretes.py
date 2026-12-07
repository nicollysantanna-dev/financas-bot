from datetime import date

import pytest

from financas.aplicacao.lembretes import ServicoLembretes
from financas.dominio.auditoria import Origem
from tests.construtores import uma_proposta


@pytest.fixture
def lembretes(fabrica, relogio):
    return ServicoLembretes(fabrica, relogio, dias_antecedencia=3)


def _resumo(lista):
    return [(x.compromisso.descricao, x.ocorrencia.vencimento, x.dias_restantes) for x in lista]


def test_lembra_no_dia_e_tres_dias_antes(servico, lembretes):
    servico.cadastrar(uma_proposta(descricao="Hoje", dia_vencimento=7), Origem.MANUAL)
    servico.cadastrar(uma_proposta(descricao="Em3", dia_vencimento=10), Origem.MANUAL)
    servico.cadastrar(uma_proposta(descricao="Em2", dia_vencimento=9), Origem.MANUAL)
    assert _resumo(lembretes.a_enviar()) == [
        ("Hoje", date(2026, 12, 7), 0),
        ("Em3", date(2026, 12, 10), 3),
    ]


def test_nao_lembra_paga_nem_de_compromisso_encerrado(servico, lembretes, fabrica):
    pago = servico.cadastrar(uma_proposta(descricao="Pago", dia_vencimento=7), Origem.MANUAL)
    encerrado = servico.cadastrar(uma_proposta(descricao="Fim", dia_vencimento=10), Origem.MANUAL)
    with fabrica() as uow:
        oc = uow.ocorrencias.listar_do_compromisso(pago.id)[0]
    servico.pagar(oc.id, Origem.LEMBRETE)
    servico.encerrar(encerrado.id, Origem.MANUAL)
    assert lembretes.a_enviar() == []


def test_nao_repete_no_mesmo_dia_apos_reinicio(servico, lembretes):
    servico.cadastrar(uma_proposta(dia_vencimento=7), Origem.MANUAL)
    for lembrete in lembretes.a_enviar():
        lembretes.marcar_enviado(lembrete.ocorrencia.id)
    assert lembretes.a_enviar() == []


def test_dia_seguinte_volta_a_lembrar_no_vencimento(servico, lembretes, relogio):
    servico.cadastrar(uma_proposta(dia_vencimento=10), Origem.MANUAL)
    [primeiro] = lembretes.a_enviar()
    assert primeiro.dias_restantes == 3
    lembretes.marcar_enviado(primeiro.ocorrencia.id)
    relogio.avancar(1)
    assert lembretes.a_enviar() == []
    relogio.avancar(2)
    [no_dia] = lembretes.a_enviar()
    assert no_dia.dias_restantes == 0
