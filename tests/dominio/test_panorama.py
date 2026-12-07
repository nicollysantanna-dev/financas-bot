from datetime import date
from types import SimpleNamespace

import pytest

from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.panorama import LinhaCredor, calcular_panorama
from tests.construtores import um_compromisso, uma_ocorrencia

HOJE = date(2026, 12, 7)


@pytest.fixture
def cenario():
    compromissos = [
        um_compromisso(
            id="emp",
            descricao="Financiamento",
            credor="Caixa",
            tipo=TipoCompromisso.EMPRESTIMO,
            valor_parcela=Dinheiro(89_000),
            dia_vencimento=10,
            parcelas_total=48,
            parcelas_restantes=30,
            saldo_quitacao=Dinheiro(2_100_000),
            saldo_quitacao_em=date(2026, 9, 1),
        ),
        um_compromisso(
            id="nu",
            descricao="Cartão Nubank",
            credor="Nubank",
            tipo=TipoCompromisso.CARTAO,
            valor_parcela=Dinheiro(124_000),
            dia_vencimento=15,
        ),
        um_compromisso(
            id="alu",
            descricao="Aluguel",
            credor="Imobiliária",
            valor_parcela=Dinheiro(150_000),
            dia_vencimento=5,
        ),
        um_compromisso(
            id="net",
            descricao="Netflix",
            credor="Netflix",
            tipo=TipoCompromisso.ASSINATURA,
            valor_parcela=Dinheiro(5_590),
            dia_vencimento=20,
        ),
        um_compromisso(
            id="velho",
            descricao="Geladeira",
            credor="Loja",
            tipo=TipoCompromisso.PARCELAMENTO,
            valor_parcela=Dinheiro(10_000),
            parcelas_total=10,
            parcelas_restantes=3,
            ativo=False,
        ),
    ]
    ocorrencias = [
        uma_ocorrencia(
            id="1",
            compromisso_id="nu",
            vencimento=date(2026, 12, 15),
            valor=Dinheiro(124_000),
            estimado=True,
        ),
        uma_ocorrencia(
            id="2", compromisso_id="alu", vencimento=date(2026, 12, 5), valor=Dinheiro(150_000)
        ),
        uma_ocorrencia(
            id="3", compromisso_id="net", vencimento=date(2026, 12, 20), valor=Dinheiro(5_590)
        ),
        uma_ocorrencia(
            id="4", compromisso_id="emp", vencimento=date(2026, 12, 10), valor=Dinheiro(89_000)
        ),
        uma_ocorrencia(
            id="5",
            compromisso_id="nu",
            vencimento=date(2027, 1, 15),
            valor=Dinheiro(124_000),
            estimado=True,
        ),
    ]
    return SimpleNamespace(compromissos=compromissos, ocorrencias=ocorrencias)


def test_panorama_cenario_completo(cenario):
    p = calcular_panorama(cenario.compromissos, cenario.ocorrencias, HOJE)
    assert p.total_devido == Dinheiro(2_670_000 + 124_000 + 150_000)
    assert p.total_devido_tem_estimativa is True
    assert p.custo_fixo_mensal == Dinheiro(150_000 + 5_590)
    assert [o.vencimento for o in p.atrasadas] == [date(2026, 12, 5)]
    assert [o.vencimento for o in p.proximos_30_dias] == [
        date(2026, 12, 10),
        date(2026, 12, 15),
        date(2026, 12, 20),
    ]
    assert p.por_credor[0] == LinhaCredor("Caixa", Dinheiro(2_670_000))
    assert p.por_credor[1] == LinhaCredor("Nubank", Dinheiro(124_000))
    assert len(p.por_credor) == 2
    assert p.economia_quitacao == Dinheiro(570_000)
    assert [c.credor for c in p.quitacoes_desatualizadas] == ["Caixa"]


def test_cartao_sem_ocorrencia_usa_valor_da_parcela():
    nu = um_compromisso(
        id="nu",
        credor="Nubank",
        tipo=TipoCompromisso.CARTAO,
        valor_parcela=Dinheiro(50_000),
        dia_vencimento=15,
    )
    p = calcular_panorama([nu], [], HOJE)
    assert p.total_devido == Dinheiro(50_000)
    assert p.total_devido_tem_estimativa is False


def test_panorama_vazio():
    p = calcular_panorama([], [], HOJE)
    assert p.total_devido == Dinheiro.zero() and p.por_credor == [] and p.atrasadas == []
