from datetime import date

import pytest

from financas.aplicacao.compromissos import ServicoCompromissos
from financas.aplicacao.consultas import ServicoConsultas
from financas.aplicacao.erros import InterpretacaoFalhou
from financas.aplicacao.historico import ServicoHistorico
from financas.interface.controlador import ControladorBot
from tests.construtores import uma_proposta
from tests.fakes import FabricaMemoria, InterpretadorFake, RelogioFixo


@pytest.fixture
def fabrica():
    return FabricaMemoria()


@pytest.fixture
def relogio():
    return RelogioFixo(date(2026, 12, 7))


def _controlador(fabrica, relogio, interpretador):
    return ControladorBot(
        compromissos=ServicoCompromissos(fabrica, relogio),
        consultas=ServicoConsultas(fabrica, relogio),
        historico=ServicoHistorico(fabrica, relogio),
        interpretador=interpretador,
        relogio=relogio,
    )


@pytest.fixture
def interpretador():
    return InterpretadorFake(uma_proposta())


@pytest.fixture
def ctrl(fabrica, relogio, interpretador):
    return _controlador(fabrica, relogio, interpretador)


@pytest.fixture
def ctrl_ia_quebrada(fabrica, relogio):
    falha = InterpretacaoFalhou("Não consegui falar com a IA agora. Use /novo.")
    return _controlador(fabrica, relogio, InterpretadorFake(falha))
