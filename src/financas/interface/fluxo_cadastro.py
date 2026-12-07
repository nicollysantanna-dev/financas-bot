"""Cadastro guiado, passo a passo. Máquina de estados pura (sem Telegram)."""

from __future__ import annotations

from enum import Enum, auto

from financas.aplicacao.erros import CampoInvalido
from financas.aplicacao.propostas import PropostaCompromisso, converter_campo
from financas.dominio.compromisso import TipoCompromisso
from financas.interface.respostas import Botao, Resposta


class Etapa(Enum):
    TIPO = auto()
    DESCRICAO = auto()
    CREDOR = auto()
    VALOR = auto()
    DIA = auto()
    PARCELAS_TOTAL = auto()
    PARCELAS_RESTANTES = auto()
    SALDO_QUITACAO = auto()
    CONCLUIDO = auto()


# etapa -> (campo da proposta, pergunta)
_PERGUNTAS = {
    Etapa.DESCRICAO: ("descricao", "Qual o nome? (ex.: Aluguel, Financiamento do carro)"),
    Etapa.CREDOR: ("credor", "Para quem você paga? (banco, loja, empresa)"),
    Etapa.VALOR: ("valor_parcela", "Qual o valor de cada cobrança? (ex.: 1.240,50)"),
    Etapa.DIA: ("dia_vencimento", "Vence em que dia do mês? (1 a 31)"),
    Etapa.PARCELAS_TOTAL: ("parcelas_total", "Quantas parcelas no total?"),
    Etapa.PARCELAS_RESTANTES: ("parcelas_restantes", "Quantas parcelas ainda faltam pagar?"),
    Etapa.SALDO_QUITACAO: (
        "saldo_quitacao",
        "Quanto o banco cobra para quitar hoje? (veja no app do banco; ou digite 'pular')",
    ),
}


def _botoes_tipo() -> tuple[tuple[Botao, ...], ...]:
    return tuple((Botao(t.rotulo, f"tipo:{t.value}"),) for t in TipoCompromisso)


class FluxoCadastro:
    def __init__(self) -> None:
        self.etapa = Etapa.TIPO
        self._tipo: TipoCompromisso | None = None
        self._dados: dict[str, object] = {}
        self.proposta: PropostaCompromisso | None = None

    @property
    def concluido(self) -> bool:
        return self.etapa == Etapa.CONCLUIDO

    def iniciar(self) -> Resposta:
        return Resposta("Vamos cadastrar. Que tipo de compromisso é?", _botoes_tipo())

    def _proximas_etapas(self) -> list[Etapa]:
        etapas = [Etapa.DESCRICAO, Etapa.CREDOR, Etapa.VALOR, Etapa.DIA]
        if self._tipo and self._tipo.e_parcelado:
            etapas += [Etapa.PARCELAS_TOTAL, Etapa.PARCELAS_RESTANTES]
        if self._tipo == TipoCompromisso.EMPRESTIMO:
            etapas.append(Etapa.SALDO_QUITACAO)
        return etapas + [Etapa.CONCLUIDO]

    def _avancar(self) -> Resposta | None:
        etapas = self._proximas_etapas()
        self.etapa = etapas[etapas.index(self.etapa) + 1] if self.etapa in etapas else etapas[0]
        if self.etapa == Etapa.CONCLUIDO:
            self.proposta = PropostaCompromisso(tipo=self._tipo, **self._dados)
            return None
        return Resposta(_PERGUNTAS[self.etapa][1])

    def receber(self, entrada: str) -> Resposta:
        if self.etapa == Etapa.TIPO:
            valor = entrada.removeprefix("tipo:")
            if not entrada.startswith("tipo:") or valor not in TipoCompromisso:
                return Resposta("Escolha um dos tipos abaixo:", _botoes_tipo())
            self._tipo = TipoCompromisso(valor)
            return self._avancar()

        campo, pergunta = _PERGUNTAS[self.etapa]
        if self.etapa == Etapa.SALDO_QUITACAO and entrada.strip().casefold() == "pular":
            valor = None
        else:
            try:
                valor = converter_campo(campo, entrada)
            except CampoInvalido as erro:
                return Resposta(f"{erro}\n\n{pergunta}")
        erro = self._validar(campo, valor)
        if erro:
            return Resposta(f"{erro}\n\n{pergunta}")
        self._dados[campo] = valor
        resposta = self._avancar()
        return resposta or Resposta("Pronto!")

    def _validar(self, campo: str, valor: object) -> str | None:
        if campo == "dia_vencimento" and not 1 <= valor <= 31:
            return "O dia precisa estar entre 1 e 31."
        if campo == "parcelas_total" and valor < 1:
            return "O total de parcelas precisa ser pelo menos 1."
        if campo == "parcelas_restantes" and valor > self._dados["parcelas_total"]:
            return f"Não pode faltar mais que o total ({self._dados['parcelas_total']})."
        return None
