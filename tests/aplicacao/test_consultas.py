from datetime import date

import pytest

from financas.aplicacao.consultas import ServicoConsultas
from financas.aplicacao.erros import NaoEncontrado
from financas.dominio.auditoria import Origem
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from tests.construtores import uma_proposta


@pytest.fixture
def consultas(fabrica, relogio):
    return ServicoConsultas(fabrica, relogio)


def test_panorama_usa_dados_do_repositorio(servico, consultas):
    aluguel = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    emp = servico.cadastrar(
        uma_proposta(
            tipo=TipoCompromisso.EMPRESTIMO,
            descricao="Carro",
            credor="Caixa",
            valor_parcela=Dinheiro(89_000),
            parcelas_total=48,
            parcelas_restantes=30,
        ),
        Origem.MANUAL,
    )
    panorama, compromissos = consultas.panorama()
    assert panorama.total_devido == Dinheiro(2_670_000)
    assert panorama.custo_fixo_mensal == Dinheiro(150_000)
    assert set(compromissos) == {aluguel.id, emp.id}
    assert [o.vencimento for o in panorama.proximos_30_dias] == [
        date(2026, 12, 10),
        date(2026, 12, 10),
    ]


def test_pendentes_ate_inclui_atrasadas_e_ordena(servico, consultas, relogio):
    servico.cadastrar(uma_proposta(descricao="Luz", dia_vencimento=8), Origem.MANUAL)
    servico.cadastrar(uma_proposta(descricao="Água", dia_vencimento=20), Origem.MANUAL)
    relogio.avancar(5)  # hoje = 12/12; Luz de 08/12 está atrasada
    pendentes = consultas.pendentes_ate(30)
    assert [(o.vencimento, c.descricao) for o, c in pendentes] == [
        (date(2026, 12, 8), "Luz"),
        (date(2026, 12, 20), "Água"),
        (date(2027, 1, 8), "Luz"),
    ]


def test_listar_compromissos_ordena_por_tipo_e_descricao(servico, consultas):
    servico.cadastrar(uma_proposta(descricao="Luz"), Origem.MANUAL)
    servico.cadastrar(uma_proposta(descricao="Água"), Origem.MANUAL)
    c = servico.cadastrar(
        uma_proposta(tipo=TipoCompromisso.CARTAO, descricao="Nubank"), Origem.MANUAL
    )
    servico.encerrar(
        servico.cadastrar(uma_proposta(descricao="Velho"), Origem.MANUAL).id, Origem.MANUAL
    )
    assert [x.descricao for x in consultas.listar_compromissos()] == ["Nubank", "Água", "Luz"]
    assert consultas.obter_compromisso(c.id).descricao == "Nubank"


def test_obter_compromisso_inexistente(consultas):
    with pytest.raises(NaoEncontrado):
        consultas.obter_compromisso("x")
