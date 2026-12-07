from datetime import date

import pytest

from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.erros import CompromissoInvalido
from tests.construtores import um_compromisso


def test_emprestimo_saldos():
    c = um_compromisso(
        tipo=TipoCompromisso.EMPRESTIMO,
        valor_parcela=Dinheiro(89000),
        parcelas_total=48,
        parcelas_restantes=30,
        saldo_quitacao=Dinheiro(2_100_000),
        saldo_quitacao_em=date(2026, 12, 1),
    )
    assert c.saldo_nominal() == Dinheiro(2_670_000)
    assert c.economia_quitacao() == Dinheiro(570_000)
    assert not c.quitacao_desatualizada(date(2027, 1, 30))
    assert c.quitacao_desatualizada(date(2027, 1, 31))


def test_conta_fixa_nao_tem_saldo_nominal():
    assert um_compromisso().saldo_nominal() is None


def test_registrar_parcela_paga_decrementa_e_encerra_na_ultima():
    c = um_compromisso(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=2, parcelas_restantes=1)
    c.registrar_parcela_paga()
    assert c.parcelas_restantes == 0 and c.ativo is False


def test_registrar_parcela_paga_em_conta_fixa_nao_muda_nada():
    c = um_compromisso()
    c.registrar_parcela_paga()
    assert c.parcelas_restantes is None and c.ativo


def test_tipos_classificam_divida_e_custo_fixo():
    assert TipoCompromisso.CARTAO.e_divida and TipoCompromisso.CARTAO.valor_variavel
    assert TipoCompromisso.EMPRESTIMO.e_parcelado and not TipoCompromisso.EMPRESTIMO.valor_variavel
    assert not TipoCompromisso.ASSINATURA.e_divida
    assert TipoCompromisso.CONTA_FIXA.rotulo == "Conta fixa"


@pytest.mark.parametrize(
    "campos",
    [
        dict(descricao="  "),
        dict(dia_vencimento=0),
        dict(dia_vencimento=32),
        dict(valor_parcela=Dinheiro(0)),
        dict(tipo=TipoCompromisso.PARCELAMENTO),
        dict(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=10, parcelas_restantes=11),
        dict(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=0, parcelas_restantes=0),
        dict(parcelas_total=10, parcelas_restantes=5),
        dict(saldo_quitacao=Dinheiro(100)),
    ],
)
def test_compromisso_invalido(campos):
    with pytest.raises(CompromissoInvalido):
        um_compromisso(**campos)
