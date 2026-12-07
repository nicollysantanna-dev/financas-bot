"""/historico: lista as alterações e permite desfazer cada uma (ou um lote inteiro)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from financas.aplicacao.auditar import registrar_alteracao
from financas.aplicacao.erros import ConflitoAoDesfazer, JaDesfeito, NaoEncontrado
from financas.aplicacao.ocorrencias import sincronizar_ocorrencias
from financas.aplicacao.portas import FabricaUoW, Relogio, UnidadeDeTrabalho
from financas.dominio.auditoria import Entidade, Origem, RegistroAuditoria
from financas.dominio.ids import novo_id
from financas.dominio.ocorrencia import StatusOcorrencia
from financas.dominio.serializacao import (
    compromisso_de_dict,
    compromisso_para_dict,
    ocorrencia_de_dict,
    ocorrencia_para_dict,
)

# Metadados que mudam sem auditoria e não devem impedir um desfazer.
_IGNORAR_NA_COMPARACAO = {"lembrete_enviado_em"}


@dataclass(frozen=True)
class ItemHistorico:
    alvo_id: str
    momento: datetime
    origem: Origem
    descricao: str
    desfeito: bool


def _comparavel(estado: dict | None) -> dict | None:
    if estado is None:
        return None
    return {k: v for k, v in estado.items() if k not in _IGNORAR_NA_COMPARACAO}


class ServicoHistorico:
    def __init__(self, fabrica_uow: FabricaUoW, relogio: Relogio) -> None:
        self._fabrica = fabrica_uow
        self._relogio = relogio

    def listar(self, limite: int = 10) -> list[ItemHistorico]:
        itens: list[ItemHistorico] = []
        vistos: set[str] = set()
        with self._fabrica() as uow:
            # busca registros a mais porque lotes ocupam vários registros
            for registro in uow.auditoria.listar_recentes(limite * 5):
                alvo = registro.lote_id or registro.id
                if alvo in vistos:
                    continue
                vistos.add(alvo)
                registros = self._registros_do_alvo(uow, alvo)
                primeiro = registros[0]
                itens.append(
                    ItemHistorico(
                        alvo_id=alvo,
                        momento=primeiro.momento,
                        origem=primeiro.origem,
                        descricao=primeiro.descricao,
                        desfeito=any(uow.auditoria.foi_desfeito(r.id) for r in registros),
                    )
                )
                if len(itens) == limite:
                    break
        return itens

    def desfazer(self, alvo_id: str) -> str:
        with self._fabrica() as uow:
            registros = self._registros_do_alvo(uow, alvo_id)
            if any(uow.auditoria.foi_desfeito(r.id) for r in registros):
                raise JaDesfeito("Isso já foi desfeito.")
            # valida tudo antes de mexer em qualquer coisa
            for registro in reversed(registros):
                if _comparavel(self._estado_atual(uow, registro)) != _comparavel(registro.depois):
                    raise ConflitoAoDesfazer(
                        f"“{registro.descricao}” foi alterado depois. "
                        "Desfaça primeiro as alterações mais recentes."
                    )
            lote_id = novo_id()
            afetados: set[str] = set()
            for registro in registros:
                afetados.add(self._restaurar(uow, registro, lote_id))
            hoje = self._relogio.hoje()
            for compromisso_id in afetados:
                compromisso = uow.compromissos.obter(compromisso_id)
                if compromisso is not None:
                    sincronizar_ocorrencias(uow, compromisso, hoje)
        return registros[0].descricao

    @staticmethod
    def _registros_do_alvo(uow: UnidadeDeTrabalho, alvo_id: str) -> list[RegistroAuditoria]:
        registros = uow.auditoria.listar_do_lote(alvo_id)
        if not registros:
            unico = uow.auditoria.obter(alvo_id)
            registros = [unico] if unico is not None else []
        if not registros:
            raise NaoEncontrado("Não encontrei essa alteração no histórico.")
        return registros

    @staticmethod
    def _estado_atual(uow: UnidadeDeTrabalho, registro: RegistroAuditoria) -> dict | None:
        if registro.entidade == Entidade.COMPROMISSO:
            atual = uow.compromissos.obter(registro.entidade_id)
            return compromisso_para_dict(atual) if atual else None
        atual = uow.ocorrencias.obter(registro.entidade_id)
        return ocorrencia_para_dict(atual) if atual else None

    def _restaurar(self, uow: UnidadeDeTrabalho, registro: RegistroAuditoria, lote_id: str) -> str:
        """Restaura o estado `antes`, registra a reversão e devolve o compromisso afetado."""
        depois_atual = self._estado_atual(uow, registro)
        if registro.entidade == Entidade.COMPROMISSO:
            if registro.antes is None:
                restaurado = compromisso_de_dict(depois_atual)
                restaurado.ativo = False
            else:
                restaurado = compromisso_de_dict(registro.antes)
            uow.compromissos.salvar(restaurado)
            novo_estado = compromisso_para_dict(restaurado)
            compromisso_id = restaurado.id
        else:
            if registro.antes is None:
                restaurada = ocorrencia_de_dict(depois_atual)
                restaurada.status = StatusOcorrencia.CANCELADA
            else:
                restaurada = ocorrencia_de_dict(registro.antes)
            uow.ocorrencias.salvar(restaurada)
            novo_estado = ocorrencia_para_dict(restaurada)
            compromisso_id = restaurada.compromisso_id
        registrar_alteracao(
            uow,
            self._relogio,
            origem=Origem.DESFAZER,
            entidade=registro.entidade,
            entidade_id=registro.entidade_id,
            antes=depois_atual,
            depois=novo_estado,
            descricao=f"Desfez: {registro.descricao}",
            lote_id=lote_id,
            desfaz_id=registro.id,
        )
        return compromisso_id
