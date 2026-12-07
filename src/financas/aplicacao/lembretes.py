"""Seleção dos lembretes de vencimento do dia."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from financas.aplicacao.erros import NaoEncontrado
from financas.aplicacao.portas import FabricaUoW, Relogio
from financas.dominio.compromisso import Compromisso
from financas.dominio.ocorrencia import Ocorrencia


@dataclass(frozen=True)
class Lembrete:
    ocorrencia: Ocorrencia
    compromisso: Compromisso
    dias_restantes: int


class ServicoLembretes:
    def __init__(
        self, fabrica_uow: FabricaUoW, relogio: Relogio, dias_antecedencia: int = 3
    ) -> None:
        self._fabrica = fabrica_uow
        self._relogio = relogio
        self._dias = dias_antecedencia

    def a_enviar(self) -> list[Lembrete]:
        """Pendentes que vencem hoje ou daqui a N dias e ainda não foram lembradas hoje."""
        hoje = self._relogio.hoje()
        datas = {hoje, hoje + timedelta(days=self._dias)}
        with self._fabrica() as uow:
            ativos = {c.id: c for c in uow.compromissos.listar_ativos()}
            pendentes = uow.ocorrencias.listar_pendentes()
        return [
            Lembrete(o, ativos[o.compromisso_id], (o.vencimento - hoje).days)
            for o in sorted(pendentes, key=lambda o: o.vencimento)
            if o.compromisso_id in ativos
            and o.vencimento in datas
            and o.lembrete_enviado_em != hoje
        ]

    def marcar_enviado(self, ocorrencia_id: str) -> None:
        """Metadado: não entra na auditoria."""
        with self._fabrica() as uow:
            ocorrencia = uow.ocorrencias.obter(ocorrencia_id)
            if ocorrencia is None:
                raise NaoEncontrado("Não encontrei essa cobrança.")
            ocorrencia.lembrete_enviado_em = self._relogio.hoje()
            uow.ocorrencias.salvar(ocorrencia)
