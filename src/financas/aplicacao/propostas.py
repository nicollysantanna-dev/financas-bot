"""Proposta de compromisso: dados ainda não confirmados (vindos da IA ou do cadastro guiado)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from financas.aplicacao.erros import CampoInvalido
from financas.dominio.compromisso import Compromisso, TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.erros import ValorInvalido

CAMPOS_EDITAVEIS: dict[str, str] = {
    "descricao": "Descrição",
    "credor": "Credor/banco",
    "valor_parcela": "Valor da parcela",
    "dia_vencimento": "Dia do vencimento",
    "parcelas_total": "Total de parcelas",
    "parcelas_restantes": "Parcelas restantes",
    "saldo_quitacao": "Saldo para quitar hoje",
}
_CAMPOS_DINHEIRO = {"valor_parcela", "saldo_quitacao"}
_CAMPOS_INTEIROS = {"dia_vencimento", "parcelas_total", "parcelas_restantes"}


def converter_campo(campo: str, texto: str) -> object:
    """Converte o texto digitado no valor tipado do campo."""
    if campo not in CAMPOS_EDITAVEIS:
        raise CampoInvalido(f"Campo desconhecido: {campo}")
    texto = texto.strip()
    if campo in _CAMPOS_DINHEIRO:
        try:
            return Dinheiro.de_texto(texto)
        except ValorInvalido as erro:
            raise CampoInvalido(str(erro)) from erro
    if campo in _CAMPOS_INTEIROS:
        if not texto.isdigit():
            raise CampoInvalido(f"{CAMPOS_EDITAVEIS[campo]}: digite só o número (ex.: 10).")
        return int(texto)
    if not texto:
        raise CampoInvalido(f"{CAMPOS_EDITAVEIS[campo]} não pode ficar vazio.")
    return texto


@dataclass(frozen=True)
class PropostaCompromisso:
    tipo: TipoCompromisso
    descricao: str
    credor: str
    valor_parcela: Dinheiro
    dia_vencimento: int
    parcelas_total: int | None = None
    parcelas_restantes: int | None = None
    saldo_quitacao: Dinheiro | None = None

    def para_compromisso(self, id: str, hoje: date) -> Compromisso:
        return Compromisso(
            id=id,
            descricao=self.descricao,
            credor=self.credor,
            tipo=self.tipo,
            valor_parcela=self.valor_parcela,
            dia_vencimento=self.dia_vencimento,
            parcelas_total=self.parcelas_total,
            parcelas_restantes=self.parcelas_restantes,
            saldo_quitacao=self.saldo_quitacao,
            saldo_quitacao_em=hoje if self.saldo_quitacao is not None else None,
        )

    def com_campo(self, campo: str, texto: str) -> PropostaCompromisso:
        return replace(self, **{campo: converter_campo(campo, texto)})
