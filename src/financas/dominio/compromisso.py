"""Compromisso: algo que a usuária precisa pagar (dívida ou custo fixo)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from financas.dominio.dinheiro import Dinheiro
from financas.dominio.erros import CompromissoInvalido

_ROTULOS = {
    "cartao": "Cartão de crédito",
    "parcelamento": "Parcelamento",
    "emprestimo": "Empréstimo/financiamento",
    "conta_fixa": "Conta fixa",
    "assinatura": "Assinatura",
}


class TipoCompromisso(StrEnum):
    CARTAO = "cartao"
    PARCELAMENTO = "parcelamento"
    EMPRESTIMO = "emprestimo"
    CONTA_FIXA = "conta_fixa"
    ASSINATURA = "assinatura"

    @property
    def e_divida(self) -> bool:
        """Dívidas têm fim e entram no 'quanto eu devo'."""
        return self in (
            TipoCompromisso.CARTAO,
            TipoCompromisso.PARCELAMENTO,
            TipoCompromisso.EMPRESTIMO,
        )

    @property
    def e_parcelado(self) -> bool:
        return self in (TipoCompromisso.PARCELAMENTO, TipoCompromisso.EMPRESTIMO)

    @property
    def valor_variavel(self) -> bool:
        """Valor muda mês a mês; ocorrências nascem como estimativa."""
        return self in (TipoCompromisso.CARTAO, TipoCompromisso.CONTA_FIXA)

    @property
    def rotulo(self) -> str:
        return _ROTULOS[self.value]


@dataclass
class Compromisso:
    id: str
    descricao: str
    credor: str
    tipo: TipoCompromisso
    valor_parcela: Dinheiro
    dia_vencimento: int
    parcelas_total: int | None = None
    parcelas_restantes: int | None = None
    saldo_quitacao: Dinheiro | None = None
    saldo_quitacao_em: date | None = None
    ativo: bool = True

    def __post_init__(self) -> None:
        self.validar()

    def validar(self) -> None:
        if not self.descricao.strip():
            raise CompromissoInvalido("A descrição não pode ficar vazia.")
        if not 1 <= self.dia_vencimento <= 31:
            raise CompromissoInvalido("O dia do vencimento precisa estar entre 1 e 31.")
        if self.valor_parcela.centavos <= 0:
            raise CompromissoInvalido("O valor precisa ser maior que zero.")
        if self.tipo.e_parcelado:
            if self.parcelas_total is None or self.parcelas_restantes is None:
                raise CompromissoInvalido("Informe o total de parcelas e quantas faltam.")
            if self.parcelas_total < 1:
                raise CompromissoInvalido("O total de parcelas precisa ser pelo menos 1.")
            if not 0 <= self.parcelas_restantes <= self.parcelas_total:
                raise CompromissoInvalido(
                    "As parcelas restantes precisam estar entre 0 e o total de parcelas."
                )
        elif self.parcelas_total is not None or self.parcelas_restantes is not None:
            raise CompromissoInvalido(f"{self.tipo.rotulo} não tem parcelas.")
        if self.saldo_quitacao is not None and self.tipo != TipoCompromisso.EMPRESTIMO:
            raise CompromissoInvalido("Saldo de quitação só vale para empréstimo/financiamento.")

    def saldo_nominal(self) -> Dinheiro | None:
        """Parcelas restantes × parcela (inclui juros futuros)."""
        if not self.tipo.e_parcelado or self.parcelas_restantes is None:
            return None
        return self.valor_parcela * self.parcelas_restantes

    def economia_quitacao(self) -> Dinheiro | None:
        nominal = self.saldo_nominal()
        if nominal is None or self.saldo_quitacao is None:
            return None
        return nominal - self.saldo_quitacao

    def quitacao_desatualizada(self, hoje: date, limite_dias: int = 60) -> bool:
        if self.saldo_quitacao_em is None:
            return False
        return (hoje - self.saldo_quitacao_em).days > limite_dias

    def registrar_parcela_paga(self) -> None:
        if not self.tipo.e_parcelado or not self.parcelas_restantes:
            return
        self.parcelas_restantes -= 1
        if self.parcelas_restantes == 0:
            self.ativo = False
