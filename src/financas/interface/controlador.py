"""Controlador da conversa: traduz comandos, textos e botões em casos de uso.

Não conhece o Telegram: recebe strings e devolve `Resposta`. Há um único usuário,
então o estado da conversa fica num atributo.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from financas.aplicacao.compromissos import ServicoCompromissos
from financas.aplicacao.consultas import ServicoConsultas
from financas.aplicacao.erros import ErroDeAplicacao
from financas.aplicacao.historico import ServicoHistorico
from financas.aplicacao.portas import InterpretadorIA, Relogio
from financas.aplicacao.propostas import CAMPOS_EDITAVEIS, PropostaCompromisso
from financas.dominio.auditoria import Origem
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.erros import CompromissoInvalido, ErroDeDominio
from financas.dominio.ids import novo_id
from financas.interface.fluxo_cadastro import FluxoCadastro
from financas.interface.formatacao import (
    formatar_compromisso,
    formatar_item_historico,
    formatar_panorama,
    formatar_proposta,
)
from financas.interface.respostas import Botao, Resposta

logger = logging.getLogger(__name__)

AJUDA = """Oi! Eu cuido das suas contas. 💜

/panorama — quanto você deve e o que vence
/novo — cadastrar um compromisso passo a passo
/compromissos — ver, editar ou encerrar
/pagar — marcar uma conta como paga
/historico — ver e desfazer alterações
/cancelar — sair do que estiver fazendo

Você também pode me contar em uma frase, ex.:
"financiamento do carro na Caixa, 48x de 890, faltam 30, vence dia 10\""""

EXPIRADA = "Essa proposta expirou. Mande de novo ou use /novo."
BOTAO_VELHO = "Esse botão não vale mais. Use /ajuda para ver os comandos."


@dataclass
class PropostaPendente:
    proposta: PropostaCompromisso
    origem: Origem
    # identifica a proposta nos botões; botões de propostas antigas viram "expirada"
    nonce: str = field(default_factory=lambda: novo_id()[:8])


@dataclass
class EdicaoPendente:
    """Escolhendo ou digitando o valor de um campo (de uma proposta ou de um compromisso)."""

    compromisso_id: str | None
    pendente: PropostaPendente | None
    campo: str | None = None


def _campos_aplicaveis(tipo: TipoCompromisso) -> list[str]:
    campos = ["descricao", "credor", "valor_parcela", "dia_vencimento"]
    if tipo.e_parcelado:
        campos += ["parcelas_total", "parcelas_restantes"]
    if tipo == TipoCompromisso.EMPRESTIMO:
        campos.append("saldo_quitacao")
    return campos


def _botoes_campos(tipo: TipoCompromisso, alvo: str) -> tuple[tuple[Botao, ...], ...]:
    """`alvo` é o id do compromisso ou o nonce da proposta: o botão sabe o que edita."""
    return tuple(
        (Botao(CAMPOS_EDITAVEIS[c], f"campo:{alvo}:{c}"),) for c in _campos_aplicaveis(tipo)
    )


def _resposta_proposta(pendente: PropostaPendente, aviso: str = "") -> Resposta:
    n = pendente.nonce
    texto = formatar_proposta(pendente.proposta)
    return Resposta(
        f"⚠️ {aviso}\n\n{texto}" if aviso else texto,
        (
            (
                Botao("Confirmar ✅", f"prop:{n}:ok"),
                Botao("Editar ✏️", f"prop:{n}:editar"),
                Botao("Descartar 🗑️", f"prop:{n}:descartar"),
            ),
        ),
    )


class ControladorBot:
    def __init__(
        self,
        compromissos: ServicoCompromissos,
        consultas: ServicoConsultas,
        historico: ServicoHistorico,
        interpretador: InterpretadorIA,
        relogio: Relogio,
    ) -> None:
        self._compromissos = compromissos
        self._consultas = consultas
        self._historico = historico
        self._interpretador = interpretador
        self._relogio = relogio
        self._estado: FluxoCadastro | PropostaPendente | EdicaoPendente | None = None

    # ---- pontos de entrada -------------------------------------------------

    def comando(self, nome: str, args: str = "") -> Resposta:
        return self._protegido(lambda: self._comando(nome))

    def texto(self, mensagem: str) -> Resposta:
        return self._protegido(lambda: self._texto(mensagem))

    def acao(self, dados: str) -> Resposta:
        return self._protegido(lambda: self._acao(dados))

    @staticmethod
    def _protegido(funcao) -> Resposta:
        """Erros de regra viram mensagem; nunca derrubam o bot."""
        try:
            return funcao()
        except (ErroDeDominio, ErroDeAplicacao) as erro:
            return Resposta(str(erro))

    # ---- comandos ----------------------------------------------------------

    def _comando(self, nome: str) -> Resposta:
        if nome in ("start", "ajuda", "help"):
            return Resposta(AJUDA)
        if nome == "cancelar":
            self._estado = None
            return Resposta("Ok, cancelado.")
        if nome == "novo":
            self._estado = FluxoCadastro()
            return self._estado.iniciar()
        if nome == "panorama":
            panorama, compromissos = self._consultas.panorama()
            return Resposta(formatar_panorama(panorama, compromissos, self._relogio.hoje()))
        if nome == "compromissos":
            return self._listar_compromissos()
        if nome == "pagar":
            return self._listar_para_pagar()
        if nome == "historico":
            return self._listar_historico()
        return Resposta(AJUDA)

    def _listar_compromissos(self) -> Resposta:
        compromissos = self._consultas.listar_compromissos()
        if not compromissos:
            return Resposta("Nenhum compromisso cadastrado ainda. Use /novo.")
        botoes = tuple(
            (Botao(f"{c.descricao} ({c.credor})", f"comp:{c.id}"),) for c in compromissos
        )
        return Resposta("Seus compromissos (toque para ver ou editar):", botoes)

    def _listar_para_pagar(self) -> Resposta:
        pendentes = self._consultas.pendentes_ate(30)
        if not pendentes:
            return Resposta("Nada para pagar nos próximos 30 dias. 🎉")
        botoes = tuple(
            (Botao(f"{o.vencimento:%d/%m} {c.descricao} — {o.valor.formatar()}", f"pagar:{o.id}"),)
            for o, c in pendentes
        )
        return Resposta("O que você pagou?", botoes)

    def _listar_historico(self) -> Resposta:
        itens = self._historico.listar(10)
        if not itens:
            return Resposta("Nenhuma alteração ainda.")
        linhas = [f"{n}. {formatar_item_historico(i)}" for n, i in enumerate(itens, start=1)]
        botoes = tuple(
            (Botao(f"Desfazer {n}", f"desfazer:{i.alvo_id}"),)
            for n, i in enumerate(itens, start=1)
            if not i.desfeito
        )
        return Resposta("Últimas alterações:\n\n" + "\n".join(linhas), botoes)

    # ---- texto livre -------------------------------------------------------

    def _texto(self, mensagem: str) -> Resposta:
        estado = self._estado
        if isinstance(estado, FluxoCadastro):
            return self._continuar_fluxo(estado, mensagem)
        if isinstance(estado, EdicaoPendente) and estado.campo:
            return self._aplicar_edicao(estado, mensagem)
        proposta = self._interpretador.interpretar_compromisso(mensagem, self._relogio.hoje())
        self._estado = PropostaPendente(proposta, Origem.IA)
        return _resposta_proposta(self._estado)

    def _continuar_fluxo(self, fluxo: FluxoCadastro, entrada: str) -> Resposta:
        resposta = fluxo.receber(entrada)
        if not fluxo.concluido:
            return resposta
        self._estado = PropostaPendente(fluxo.proposta, Origem.MANUAL)
        return _resposta_proposta(self._estado)

    def _aplicar_edicao(self, edicao: EdicaoPendente, entrada: str) -> Resposta:
        if edicao.pendente is not None:
            nova = edicao.pendente.proposta.com_campo(edicao.campo, entrada)
            self._estado = PropostaPendente(nova, edicao.pendente.origem, edicao.pendente.nonce)
            return _resposta_proposta(self._estado)
        compromisso = self._compromissos.editar(
            edicao.compromisso_id, edicao.campo, entrada, Origem.MANUAL
        )
        self._estado = None
        return Resposta(f"Atualizado ✅\n\n{formatar_compromisso(compromisso)}")

    # ---- botões ------------------------------------------------------------

    def _acao(self, dados: str) -> Resposta:
        prefixo, _, valor = dados.partition(":")
        if prefixo == "tipo" and isinstance(self._estado, FluxoCadastro):
            return self._continuar_fluxo(self._estado, dados)
        if prefixo == "prop":
            nonce, _, operacao = valor.partition(":")
            return self._acao_proposta(nonce, operacao)
        if prefixo == "campo":
            alvo, _, campo = valor.partition(":")
            return self._escolher_campo(alvo, campo)
        if prefixo == "comp":
            c = self._consultas.obter_compromisso(valor)
            return Resposta(
                formatar_compromisso(c),
                ((Botao("Editar ✏️", f"editar:{c.id}"), Botao("Encerrar 🛑", f"encerrar:{c.id}")),),
            )
        if prefixo == "editar":
            c = self._consultas.obter_compromisso(valor)
            self._estado = EdicaoPendente(compromisso_id=c.id, pendente=None)
            return Resposta(
                f"O que você quer mudar em {c.descricao}?", _botoes_campos(c.tipo, c.id)
            )
        if prefixo == "encerrar":
            c = self._consultas.obter_compromisso(valor)
            return Resposta(
                f"Encerrar {c.descricao}? Os próximos vencimentos serão cancelados.",
                ((Botao("Sim, encerrar", f"encerrar_ok:{c.id}"),),),
            )
        if prefixo == "encerrar_ok":
            c = self._compromissos.encerrar(valor, Origem.MANUAL)
            return Resposta(f"Encerrado: {c.descricao}")
        if prefixo == "pagar":
            ocorrencia, c = self._compromissos.pagar(valor, Origem.LEMBRETE)
            extra = ""
            if c.tipo.e_parcelado:
                extra = f"\nFaltam {c.parcelas_restantes} parcelas."
            return Resposta(f"Pago ✅ {c.descricao} — {ocorrencia.valor.formatar()}{extra}")
        if prefixo == "desfazer":
            return Resposta(f"Desfeito: {self._historico.desfazer(valor)}")
        return Resposta(BOTAO_VELHO)

    def _proposta_atual(self) -> PropostaPendente | None:
        estado = self._estado
        if isinstance(estado, EdicaoPendente):
            estado = estado.pendente
        return estado if isinstance(estado, PropostaPendente) else None

    def _escolher_campo(self, alvo: str, campo: str) -> Resposta:
        if campo not in CAMPOS_EDITAVEIS:
            return Resposta(BOTAO_VELHO)
        rotulo = CAMPOS_EDITAVEIS[campo]
        pendente = self._proposta_atual()
        if pendente is not None and pendente.nonce == alvo:
            self._estado = EdicaoPendente(compromisso_id=None, pendente=pendente, campo=campo)
            return Resposta(f"Digite o novo valor para: {rotulo}")
        if len(alvo) == len(novo_id()):  # é id de compromisso (nonce de proposta é curto)
            c = self._consultas.obter_compromisso(alvo)
            self._estado = EdicaoPendente(compromisso_id=c.id, pendente=None, campo=campo)
            return Resposta(f"Digite o novo valor para: {rotulo} de {c.descricao}")
        return Resposta(EXPIRADA)

    def _acao_proposta(self, nonce: str, operacao: str) -> Resposta:
        pendente = self._proposta_atual()
        if pendente is None or pendente.nonce != nonce:
            return Resposta(EXPIRADA)
        if operacao == "descartar":
            self._estado = None
            return Resposta("Descartado.")
        if operacao == "editar":
            self._estado = EdicaoPendente(compromisso_id=None, pendente=pendente)
            return Resposta(
                "O que você quer mudar?", _botoes_campos(pendente.proposta.tipo, pendente.nonce)
            )
        if operacao == "ok":
            try:
                compromisso = self._compromissos.cadastrar(pendente.proposta, pendente.origem)
            except CompromissoInvalido as erro:
                self._estado = pendente
                return _resposta_proposta(pendente, aviso=str(erro))
            self._estado = None
            return Resposta(f"Cadastrado ✅\n\n{formatar_compromisso(compromisso)}")
        return Resposta(BOTAO_VELHO)
