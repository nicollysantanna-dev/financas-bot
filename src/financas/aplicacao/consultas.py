"""Casos de uso de leitura."""

from __future__ import annotations

import unicodedata
from datetime import timedelta

from financas.aplicacao.erros import NaoEncontrado
from financas.aplicacao.portas import FabricaUoW, Relogio
from financas.dominio.compromisso import Compromisso, TipoCompromisso
from financas.dominio.ocorrencia import Ocorrencia
from financas.dominio.panorama import Panorama, calcular_panorama

_ORDEM_TIPOS = list(TipoCompromisso)


def _chave_texto(texto: str) -> str:
    """Ordenação sem acento e sem caixa ('Água' antes de 'Luz')."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.casefold()


class ServicoConsultas:
    def __init__(self, fabrica_uow: FabricaUoW, relogio: Relogio) -> None:
        self._fabrica = fabrica_uow
        self._relogio = relogio

    def panorama(self) -> tuple[Panorama, dict[str, Compromisso]]:
        with self._fabrica() as uow:
            compromissos = {c.id: c for c in uow.compromissos.listar_ativos()}
            pendentes = uow.ocorrencias.listar_pendentes()
            for o in pendentes:
                if o.compromisso_id not in compromissos:
                    encontrado = uow.compromissos.obter(o.compromisso_id)
                    if encontrado is not None:
                        compromissos[encontrado.id] = encontrado
        panorama = calcular_panorama(list(compromissos.values()), pendentes, self._relogio.hoje())
        return panorama, compromissos

    def listar_compromissos(self) -> list[Compromisso]:
        with self._fabrica() as uow:
            ativos = uow.compromissos.listar_ativos()
        return sorted(ativos, key=lambda c: (_ORDEM_TIPOS.index(c.tipo), _chave_texto(c.descricao)))

    def obter_compromisso(self, id: str) -> Compromisso:
        with self._fabrica() as uow:
            compromisso = uow.compromissos.obter(id)
        if compromisso is None:
            raise NaoEncontrado("Não encontrei esse compromisso.")
        return compromisso

    def pendentes_ate(self, dias: int = 30) -> list[tuple[Ocorrencia, Compromisso]]:
        """Atrasadas + as que vencem até hoje + `dias`, de compromissos ativos, por data."""
        limite = self._relogio.hoje() + timedelta(days=dias)
        with self._fabrica() as uow:
            ativos = {c.id: c for c in uow.compromissos.listar_ativos()}
            pendentes = uow.ocorrencias.listar_pendentes()
        selecionadas = [
            (o, ativos[o.compromisso_id])
            for o in pendentes
            if o.compromisso_id in ativos and o.vencimento <= limite
        ]
        return sorted(
            selecionadas, key=lambda par: (par[0].vencimento, _chave_texto(par[1].descricao))
        )
