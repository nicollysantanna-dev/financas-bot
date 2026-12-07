"""Construtores de objetos de teste com valores padrão legíveis."""

from datetime import date

from financas.dominio.compromisso import Compromisso, TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ocorrencia import Ocorrencia


def um_compromisso(**sobrescritas) -> Compromisso:
    campos = dict(
        id="c1",
        descricao="Aluguel",
        credor="Imobiliária",
        tipo=TipoCompromisso.CONTA_FIXA,
        valor_parcela=Dinheiro(150_000),
        dia_vencimento=10,
    )
    campos.update(sobrescritas)
    return Compromisso(**campos)


def uma_ocorrencia(**sobrescritas) -> Ocorrencia:
    campos = dict(
        id="o1",
        compromisso_id="c1",
        vencimento=date(2026, 12, 10),
        valor=Dinheiro(150_000),
        estimado=False,
    )
    campos.update(sobrescritas)
    return Ocorrencia(**campos)


def uma_proposta(**sobrescritas):
    from financas.aplicacao.propostas import PropostaCompromisso

    campos = dict(
        tipo=TipoCompromisso.CONTA_FIXA,
        descricao="Aluguel",
        credor="Imobiliária",
        valor_parcela=Dinheiro(150_000),
        dia_vencimento=10,
    )
    campos.update(sobrescritas)
    return PropostaCompromisso(**campos)
