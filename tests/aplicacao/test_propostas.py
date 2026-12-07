from datetime import date

import pytest

from financas.aplicacao.erros import CampoInvalido
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from tests.construtores import uma_proposta


def test_com_campo_converte_valor():
    p = uma_proposta().com_campo("valor_parcela", "1.600")
    assert p.valor_parcela == Dinheiro(160_000)


def test_com_campo_converte_inteiros_e_texto():
    p = uma_proposta().com_campo("dia_vencimento", " 15 ").com_campo("credor", " Itaú ")
    assert p.dia_vencimento == 15 and p.credor == "Itaú"


def test_com_campo_invalido():
    with pytest.raises(CampoInvalido):
        uma_proposta().com_campo("dia_vencimento", "dez")
    with pytest.raises(CampoInvalido):
        uma_proposta().com_campo("valor_parcela", "abc")
    with pytest.raises(CampoInvalido):
        uma_proposta().com_campo("inexistente", "1")


def test_para_compromisso_marca_data_da_quitacao():
    p = uma_proposta(
        tipo=TipoCompromisso.EMPRESTIMO,
        parcelas_total=48,
        parcelas_restantes=30,
        saldo_quitacao=Dinheiro(2_100_000),
    )
    c = p.para_compromisso("x", date(2026, 12, 7))
    assert c.id == "x" and c.saldo_quitacao_em == date(2026, 12, 7)
