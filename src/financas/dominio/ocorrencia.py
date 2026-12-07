"""Ocorrência: uma cobrança concreta de um compromisso (ex.: fatura de janeiro)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from financas.dominio.dinheiro import Dinheiro
from financas.dominio.erros import OcorrenciaCancelada, OcorrenciaJaPaga


class StatusOcorrencia(StrEnum):
    PENDENTE = "pendente"
    PAGA = "paga"
    CANCELADA = "cancelada"


@dataclass
class Ocorrencia:
    id: str
    compromisso_id: str
    vencimento: date
    valor: Dinheiro
    estimado: bool
    status: StatusOcorrencia = StatusOcorrencia.PENDENTE
    paga_em: date | None = None
    lembrete_enviado_em: date | None = None

    @property
    def pendente(self) -> bool:
        return self.status == StatusOcorrencia.PENDENTE

    def esta_atrasada(self, hoje: date) -> bool:
        return self.pendente and self.vencimento < hoje

    def pagar(self, hoje: date) -> None:
        if self.status == StatusOcorrencia.PAGA:
            raise OcorrenciaJaPaga("Essa conta já estava paga ✅")
        if self.status == StatusOcorrencia.CANCELADA:
            raise OcorrenciaCancelada("Essa cobrança foi cancelada e não pode ser paga.")
        self.status = StatusOcorrencia.PAGA
        self.paga_em = hoje
