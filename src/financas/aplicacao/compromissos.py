"""Casos de uso de escrita sobre compromissos."""

from __future__ import annotations

from financas.aplicacao.auditar import registrar_alteracao
from financas.aplicacao.erros import NaoEncontrado
from financas.aplicacao.ocorrencias import sincronizar_ocorrencias
from financas.aplicacao.portas import FabricaUoW, Relogio, UnidadeDeTrabalho
from financas.aplicacao.propostas import CAMPOS_EDITAVEIS, PropostaCompromisso, converter_campo
from financas.dominio.auditoria import Entidade, Origem
from financas.dominio.compromisso import Compromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ids import novo_id
from financas.dominio.ocorrencia import Ocorrencia
from financas.dominio.serializacao import (
    compromisso_de_dict,
    compromisso_para_dict,
    ocorrencia_para_dict,
)


def _exibir(valor: object) -> str:
    if valor is None:
        return "—"
    if isinstance(valor, Dinheiro):
        return valor.formatar()
    return str(valor)


class ServicoCompromissos:
    def __init__(self, fabrica_uow: FabricaUoW, relogio: Relogio) -> None:
        self._fabrica = fabrica_uow
        self._relogio = relogio

    def _obter(self, uow: UnidadeDeTrabalho, id: str) -> Compromisso:
        compromisso = uow.compromissos.obter(id)
        if compromisso is None:
            raise NaoEncontrado("Não encontrei esse compromisso.")
        return compromisso

    def _gravar(
        self,
        uow,
        antes: dict | None,
        depois: Compromisso,
        origem: Origem,
        descricao: str,
        lote_id: str | None = None,
    ) -> None:
        uow.compromissos.salvar(depois)
        registrar_alteracao(
            uow,
            self._relogio,
            origem=origem,
            entidade=Entidade.COMPROMISSO,
            entidade_id=depois.id,
            antes=antes,
            depois=compromisso_para_dict(depois),
            descricao=descricao,
            lote_id=lote_id,
        )
        sincronizar_ocorrencias(uow, depois, self._relogio.hoje())

    def cadastrar(self, proposta: PropostaCompromisso, origem: Origem) -> Compromisso:
        compromisso = proposta.para_compromisso(novo_id(), self._relogio.hoje())
        with self._fabrica() as uow:
            self._gravar(
                uow,
                None,
                compromisso,
                origem,
                f"Cadastrou: {compromisso.descricao} ({compromisso.credor})",
            )
        return compromisso

    def editar(self, id: str, campo: str, texto: str, origem: Origem) -> Compromisso:
        valor = converter_campo(campo, texto)
        with self._fabrica() as uow:
            atual = self._obter(uow, id)
            antes = compromisso_para_dict(atual)
            novo = compromisso_de_dict(antes)
            valor_antigo = getattr(novo, campo)
            setattr(novo, campo, valor)
            if campo == "saldo_quitacao":
                novo.saldo_quitacao_em = self._relogio.hoje()
            novo.validar()
            descricao = (
                f"Editou {CAMPOS_EDITAVEIS[campo]} de {atual.descricao}: "
                f"{_exibir(valor_antigo)} → {_exibir(valor)}"
            )
            self._gravar(uow, antes, novo, origem, descricao)
        return novo

    def encerrar(self, id: str, origem: Origem) -> Compromisso:
        with self._fabrica() as uow:
            compromisso = self._obter(uow, id)
            antes = compromisso_para_dict(compromisso)
            compromisso.ativo = False
            self._gravar(uow, antes, compromisso, origem, f"Encerrou: {compromisso.descricao}")
        return compromisso

    def pagar(self, ocorrencia_id: str, origem: Origem) -> tuple[Ocorrencia, Compromisso]:
        """Marca a ocorrência como paga e, se parcelado, desconta uma parcela (um só lote)."""
        hoje = self._relogio.hoje()
        with self._fabrica() as uow:
            ocorrencia = uow.ocorrencias.obter(ocorrencia_id)
            if ocorrencia is None:
                raise NaoEncontrado("Não encontrei essa cobrança.")
            compromisso = self._obter(uow, ocorrencia.compromisso_id)
            antes_ocorrencia = ocorrencia_para_dict(ocorrencia)
            antes_compromisso = compromisso_para_dict(compromisso)
            ocorrencia.pagar(hoje)
            compromisso.registrar_parcela_paga()

            lote_id = novo_id()
            uow.ocorrencias.salvar(ocorrencia)
            registrar_alteracao(
                uow,
                self._relogio,
                origem=origem,
                entidade=Entidade.OCORRENCIA,
                entidade_id=ocorrencia.id,
                antes=antes_ocorrencia,
                depois=ocorrencia_para_dict(ocorrencia),
                descricao=(
                    f"Pagou: {compromisso.descricao} ({compromisso.credor}) — "
                    f"vencimento {ocorrencia.vencimento:%d/%m/%Y} — "
                    f"{ocorrencia.valor.formatar()}"
                ),
                lote_id=lote_id,
            )
            if compromisso_para_dict(compromisso) != antes_compromisso:
                restantes = compromisso.parcelas_restantes
                self._gravar(
                    uow,
                    antes_compromisso,
                    compromisso,
                    origem,
                    f"Parcelas restantes de {compromisso.descricao}: {restantes}",
                    lote_id=lote_id,
                )
            else:
                sincronizar_ocorrencias(uow, compromisso, hoje)
        return ocorrencia, compromisso

    def sincronizar_todos(self) -> None:
        with self._fabrica() as uow:
            for compromisso in uow.compromissos.listar_ativos():
                sincronizar_ocorrencias(uow, compromisso, self._relogio.hoje())
