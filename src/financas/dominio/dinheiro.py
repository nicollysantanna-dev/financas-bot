"""Valor monetário em centavos. Nunca usamos float para dinheiro."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from financas.dominio.erros import ValorInvalido

_EXEMPLOS = "Exemplos: 40, 40,50, 1.240,50"
_COM_VIRGULA = re.compile(r"^\d{1,3}(\.\d{3})*,\d{1,2}$|^\d+,\d{1,2}$")
_SEM_VIRGULA_DECIMAL = re.compile(r"^\d+\.\d{2}$")
_SEM_VIRGULA_MILHAR = re.compile(r"^\d{1,3}(\.\d{3})+$|^\d+$")


@dataclass(frozen=True, order=True)
class Dinheiro:
    centavos: int

    @classmethod
    def zero(cls) -> Dinheiro:
        return cls(0)

    @classmethod
    def de_texto(cls, texto: str) -> Dinheiro:
        """Interpreta um valor digitado no formato brasileiro. Aceita só valores positivos."""
        limpo = re.sub(r"(?i)r\$", "", texto).replace(" ", "").strip()
        if _COM_VIRGULA.match(limpo):
            normalizado = limpo.replace(".", "").replace(",", ".")
        elif _SEM_VIRGULA_DECIMAL.match(limpo):
            normalizado = limpo
        elif _SEM_VIRGULA_MILHAR.match(limpo):
            normalizado = limpo.replace(".", "")
        else:
            raise ValorInvalido(f"Valor inválido: '{texto.strip()}'. {_EXEMPLOS}")
        try:
            centavos = int(Decimal(normalizado) * 100)
        except InvalidOperation as erro:  # pragma: no cover - regex já garante formato
            raise ValorInvalido(f"Valor inválido: '{texto.strip()}'. {_EXEMPLOS}") from erro
        if centavos <= 0:
            raise ValorInvalido(f"O valor precisa ser maior que zero. {_EXEMPLOS}")
        return cls(centavos)

    def __add__(self, outro: Dinheiro) -> Dinheiro:
        return Dinheiro(self.centavos + outro.centavos)

    def __sub__(self, outro: Dinheiro) -> Dinheiro:
        return Dinheiro(self.centavos - outro.centavos)

    def __mul__(self, fator: int) -> Dinheiro:
        return Dinheiro(self.centavos * fator)

    def formatar(self) -> str:
        sinal = "-" if self.centavos < 0 else ""
        reais, centavos = divmod(abs(self.centavos), 100)
        reais_formatado = f"{reais:,}".replace(",", ".")
        return f"{sinal}R$ {reais_formatado},{centavos:02d}"
