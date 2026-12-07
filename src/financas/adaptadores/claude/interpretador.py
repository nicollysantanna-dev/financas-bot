"""Adaptador: usa a API do Claude para transformar uma frase em PropostaCompromisso."""

from __future__ import annotations

import logging
from datetime import date

import anthropic

from financas.aplicacao.erros import InterpretacaoFalhou
from financas.aplicacao.propostas import PropostaCompromisso
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.erros import ErroDeDominio

logger = logging.getLogger(__name__)

NOME_FERRAMENTA = "registrar_compromisso"
_SUGESTAO = "Tente de novo ou use /novo para cadastrar passo a passo."

FERRAMENTA = {
    "name": NOME_FERRAMENTA,
    "description": "Registra um compromisso financeiro descrito pela usuária.",
    "input_schema": {
        "type": "object",
        "properties": {
            "tipo": {"type": "string", "enum": [t.value for t in TipoCompromisso]},
            "descricao": {
                "type": "string",
                "description": "Nome curto, ex.: 'Financiamento do carro'",
            },
            "credor": {"type": "string", "description": "Banco, loja ou empresa que recebe"},
            "valor_parcela": {
                "type": "string",
                "description": "Valor de cada cobrança em reais, como a usuária escreveu",
            },
            "dia_vencimento": {"type": "integer", "minimum": 1, "maximum": 31},
            "parcelas_total": {"type": ["integer", "null"]},
            "parcelas_restantes": {"type": ["integer", "null"]},
            "saldo_quitacao": {
                "type": ["string", "null"],
                "description": "Valor para quitar hoje, só se a usuária disser",
            },
            "campos_faltando": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Nomes (em português) dos dados necessários que ela não informou",
            },
        },
        "required": [
            "tipo",
            "descricao",
            "credor",
            "valor_parcela",
            "dia_vencimento",
            "campos_faltando",
        ],
    },
}

_SISTEMA = """Você extrai compromissos financeiros de mensagens em português do Brasil.
Hoje é {hoje}.
Tipos:
- cartao: fatura de cartão de crédito (valor varia todo mês)
- parcelamento: compra parcelada fora do cartão (carnê, crediário)
- emprestimo: empréstimo ou financiamento (carro, casa, consignado)
- conta_fixa: conta que se repete sem fim (aluguel, luz, internet, condomínio)
- assinatura: serviço recorrente (streaming, app, academia)
Regras:
- Parcelamento e empréstimo exigem parcelas_total e parcelas_restantes; os outros tipos usam null.
- Se a pessoa diz "faltam N", parcelas_restantes = N. Se diz "paguei N de M",
  parcelas_restantes = M - N.
- NÃO invente dados. Todo dado necessário que não foi dito vai em campos_faltando
  (ex.: "dia do vencimento", "credor", "valor", "total de parcelas").
- Sempre chame a ferramenta registrar_compromisso."""


class InterpretadorClaude:
    def __init__(self, cliente: anthropic.Anthropic, modelo: str = "claude-haiku-5-5") -> None:
        self._cliente = cliente
        self._modelo = modelo

    def interpretar_compromisso(self, texto: str, hoje: date) -> PropostaCompromisso:
        try:
            resposta = self._cliente.messages.create(
                model=self._modelo,
                max_tokens=1024,
                system=_SISTEMA.format(hoje=hoje.strftime("%d/%m/%Y")),
                tools=[FERRAMENTA],
                tool_choice={"type": "tool", "name": NOME_FERRAMENTA},
                messages=[{"role": "user", "content": texto}],
            )
        except anthropic.APIError as erro:
            logger.warning("falha ao chamar a API do Claude: %s", erro)
            raise InterpretacaoFalhou(f"Não consegui falar com a IA agora. {_SUGESTAO}") from erro

        dados = next(
            (
                bloco.input
                for bloco in resposta.content
                if getattr(bloco, "type", None) == "tool_use" and bloco.name == NOME_FERRAMENTA
            ),
            None,
        )
        if dados is None:
            raise InterpretacaoFalhou(f"Não entendi a mensagem. {_SUGESTAO}")

        faltando = dados.get("campos_faltando") or []
        if faltando:
            raise InterpretacaoFalhou(
                f"Não entendi: {', '.join(faltando)}. Tente de novo com esses dados ou use /novo."
            )

        try:
            saldo = dados.get("saldo_quitacao")
            proposta = PropostaCompromisso(
                tipo=TipoCompromisso(dados["tipo"]),
                descricao=str(dados["descricao"]).strip() if dados.get("descricao") else "",
                credor=str(dados["credor"]).strip() if dados.get("credor") else "",
                valor_parcela=Dinheiro.de_texto(str(dados["valor_parcela"])),
                dia_vencimento=int(dados["dia_vencimento"]),
                parcelas_total=dados.get("parcelas_total"),
                parcelas_restantes=dados.get("parcelas_restantes"),
                saldo_quitacao=Dinheiro.de_texto(str(saldo)) if saldo else None,
            )
            if not proposta.credor:
                raise InterpretacaoFalhou(f"Não entendi: credor. {_SUGESTAO}")
            proposta.para_compromisso("validacao", hoje)
        except (KeyError, TypeError, ValueError, ErroDeDominio) as erro:
            raise InterpretacaoFalhou(f"Entendi algo inconsistente: {erro}. {_SUGESTAO}") from erro
        return proposta
