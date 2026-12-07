import json
from datetime import date

from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ocorrencia import StatusOcorrencia
from financas.dominio.serializacao import (
    compromisso_de_dict,
    compromisso_para_dict,
    ocorrencia_de_dict,
    ocorrencia_para_dict,
)
from tests.construtores import um_compromisso, uma_ocorrencia


def test_compromisso_ida_e_volta_e_json():
    c = um_compromisso(
        tipo=TipoCompromisso.EMPRESTIMO,
        parcelas_total=48,
        parcelas_restantes=30,
        saldo_quitacao=Dinheiro(2_100_000),
        saldo_quitacao_em=date(2026, 12, 1),
    )
    d = compromisso_para_dict(c)
    assert json.loads(json.dumps(d)) == d
    assert compromisso_de_dict(d) == c


def test_compromisso_simples_ida_e_volta():
    c = um_compromisso(ativo=False)
    assert compromisso_de_dict(json.loads(json.dumps(compromisso_para_dict(c)))) == c


def test_ocorrencia_ida_e_volta():
    o = uma_ocorrencia(status=StatusOcorrencia.PAGA, paga_em=date(2026, 12, 7))
    assert ocorrencia_de_dict(json.loads(json.dumps(ocorrencia_para_dict(o)))) == o
