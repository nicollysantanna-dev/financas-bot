import os
from datetime import date
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from financas.adaptadores.claude.interpretador import InterpretadorClaude
from financas.aplicacao.erros import InterpretacaoFalhou
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro

HOJE = date(2026, 12, 7)
FINANCIAMENTO = {
    "tipo": "emprestimo",
    "descricao": "Financiamento do carro",
    "credor": "Caixa",
    "valor_parcela": "890",
    "dia_vencimento": 10,
    "parcelas_total": 48,
    "parcelas_restantes": 30,
    "saldo_quitacao": None,
    "campos_faltando": [],
}


class _Mensagens:
    def __init__(self, resposta):
        self.resposta = resposta
        self.chamadas = []

    def create(self, **kwargs):
        self.chamadas.append(kwargs)
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta


def _cliente(resposta):
    return SimpleNamespace(messages=_Mensagens(resposta))


def _tool_use(dados):
    return SimpleNamespace(
        content=[
            SimpleNamespace(type="text", text="ok"),
            SimpleNamespace(type="tool_use", name="registrar_compromisso", input=dados),
        ]
    )


def _interpretar(resposta):
    return InterpretadorClaude(_cliente(resposta)).interpretar_compromisso("...", HOJE)


def test_converte_financiamento():
    p = _interpretar(_tool_use(FINANCIAMENTO))
    assert p.tipo == TipoCompromisso.EMPRESTIMO and p.credor == "Caixa"
    assert p.valor_parcela == Dinheiro(89_000) and p.parcelas_restantes == 30
    assert p.saldo_quitacao is None


def test_envia_data_de_hoje_e_forca_ferramenta():
    cliente = _cliente(_tool_use(FINANCIAMENTO))
    InterpretadorClaude(cliente, modelo="m").interpretar_compromisso("aluguel 1500", HOJE)
    chamada = cliente.messages.chamadas[0]
    assert chamada["model"] == "m"
    assert chamada["tool_choice"] == {"type": "tool", "name": "registrar_compromisso"}
    assert "07/12/2026" in chamada["system"]
    assert chamada["messages"] == [{"role": "user", "content": "aluguel 1500"}]


def test_campos_faltando_vira_falha_com_nomes():
    dados = {**FINANCIAMENTO, "campos_faltando": ["dia do vencimento", "credor"]}
    with pytest.raises(InterpretacaoFalhou) as erro:
        _interpretar(_tool_use(dados))
    assert "dia do vencimento, credor" in str(erro.value) and "/novo" in str(erro.value)


def test_erro_da_api_vira_falha():
    falha = anthropic.APIConnectionError(request=httpx.Request("POST", "https://x"))
    with pytest.raises(InterpretacaoFalhou) as erro:
        _interpretar(falha)
    assert "/novo" in str(erro.value)


def test_sem_tool_use_vira_falha():
    with pytest.raises(InterpretacaoFalhou):
        _interpretar(SimpleNamespace(content=[SimpleNamespace(type="text", text="oi")]))


@pytest.mark.parametrize(
    "alteracao",
    [
        {"dia_vencimento": 45},
        {"valor_parcela": "abc"},
        {"tipo": "outro"},
        {"parcelas_total": None},
        {"descricao": None},
    ],
)
def test_dados_invalidos_viram_falha(alteracao):
    with pytest.raises(InterpretacaoFalhou):
        _interpretar(_tool_use({**FINANCIAMENTO, **alteracao}))


@pytest.mark.integracao
@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="sem ANTHROPIC_API_KEY")
def test_integracao_real():
    interpretador = InterpretadorClaude(anthropic.Anthropic())
    p = interpretador.interpretar_compromisso(
        "financiamento do carro na Caixa, 48x de 890, faltam 30, vence dia 10", HOJE
    )
    assert p.tipo == TipoCompromisso.EMPRESTIMO
    assert p.valor_parcela == Dinheiro(89_000) and p.parcelas_restantes == 30
