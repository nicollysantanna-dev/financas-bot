"""Adaptador de entrada: liga o Telegram ao ControladorBot e agenda a rotina diária."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta
from zoneinfo import ZoneInfo

from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    ApplicationHandlerStop,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    TypeHandler,
    filters,
)

from financas.aplicacao.compromissos import ServicoCompromissos
from financas.aplicacao.lembretes import ServicoLembretes
from financas.config import Config
from financas.interface.controlador import ControladorBot
from financas.interface.formatacao import formatar_lembrete
from financas.interface.respostas import Botao, Resposta

logger = logging.getLogger(__name__)
FUSO = ZoneInfo("America/Sao_Paulo")
COMANDOS = {
    "panorama": "Quanto você deve e o que vence",
    "novo": "Cadastrar um compromisso",
    "compromissos": "Ver, editar ou encerrar",
    "pagar": "Marcar uma conta como paga",
    "historico": "Ver e desfazer alterações",
    "cancelar": "Sair do que estiver fazendo",
    "ajuda": "Como usar",
}
ERRO_GENERICO = "Algo deu errado, nada foi alterado. 😕"


def para_teclado(resposta: Resposta) -> InlineKeyboardMarkup | None:
    if not resposta.botoes:
        return None
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(b.texto, callback_data=b.acao) for b in linha]
            for linha in resposta.botoes
        ]
    )


def construir_aplicacao(
    config: Config,
    controlador: ControladorBot,
    lembretes: ServicoLembretes,
    compromissos: ServicoCompromissos,
    ao_backup: Callable[[], object],
) -> Application:
    app = ApplicationBuilder().token(config.telegram_token).build()
    autorizado = filters.Chat(chat_id=config.chat_id)

    async def responder(update: Update, resposta: Resposta) -> None:
        await update.effective_chat.send_message(
            resposta.texto, reply_markup=para_teclado(resposta)
        )

    async def bloquear_desconhecidos(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        chat = update.effective_chat
        if chat is None or chat.id != config.chat_id:
            logger.warning("update ignorado de chat %s", chat.id if chat else None)
            raise ApplicationHandlerStop

    async def ao_comando(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        nome = update.effective_message.text.split()[0].lstrip("/").split("@")[0]
        await responder(update, await asyncio.to_thread(controlador.comando, nome))

    async def ao_texto(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        resposta = await asyncio.to_thread(controlador.texto, update.effective_message.text)
        await responder(update, resposta)

    async def ao_botao(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        consulta = update.callback_query
        await consulta.answer()
        try:
            # tira os botões da mensagem original para evitar clique duplo
            await consulta.edit_message_reply_markup(None)
        except Exception:  # noqa: BLE001 - mensagem antiga demais para editar não é problema
            logger.debug("não foi possível remover os botões", exc_info=True)
        await responder(update, await asyncio.to_thread(controlador.acao, consulta.data))

    async def rotina_diaria(contexto: ContextTypes.DEFAULT_TYPE) -> None:
        await asyncio.to_thread(compromissos.sincronizar_todos)
        for lembrete in await asyncio.to_thread(lembretes.a_enviar):
            try:
                teclado = para_teclado(
                    Resposta("", ((Botao("Paguei ✅", f"pagar:{lembrete.ocorrencia.id}"),),))
                )
                await contexto.bot.send_message(
                    config.chat_id, formatar_lembrete(lembrete), reply_markup=teclado
                )
                await asyncio.to_thread(lembretes.marcar_enviado, lembrete.ocorrencia.id)
            except Exception:
                logger.exception("falha ao enviar lembrete %s", lembrete.ocorrencia.id)
        try:
            caminho = await asyncio.to_thread(ao_backup)
            logger.info("backup feito: %s", caminho)
        except Exception:
            logger.exception("falha no backup")

    async def ao_erro(update: object, contexto: ContextTypes.DEFAULT_TYPE) -> None:
        logger.exception("erro inesperado", exc_info=contexto.error)
        if isinstance(update, Update) and update.effective_chat is not None:
            await update.effective_chat.send_message(ERRO_GENERICO)

    async def ao_iniciar(aplicacao: Application) -> None:
        await aplicacao.bot.set_my_commands([BotCommand(n, d) for n, d in COMANDOS.items()])

    app.add_handler(TypeHandler(Update, bloquear_desconhecidos), group=-1)
    nomes = list(COMANDOS) + ["start", "help"]
    app.add_handler(CommandHandler(nomes, ao_comando, filters=autorizado))
    app.add_handler(MessageHandler(autorizado & filters.TEXT & ~filters.COMMAND, ao_texto))
    app.add_handler(_CallbackAutorizado(ao_botao, config.chat_id))
    app.add_error_handler(ao_erro)
    app.post_init = ao_iniciar

    app.job_queue.run_daily(
        rotina_diaria, time=config.hora_lembrete.replace(tzinfo=FUSO), name="rotina_diaria"
    )
    app.job_queue.run_once(rotina_diaria, when=timedelta(seconds=10), name="rotina_ao_iniciar")
    return app


class _CallbackAutorizado(CallbackQueryHandler):
    """CallbackQueryHandler não aceita `filters`; checamos o chat aqui."""

    def __init__(self, callback, chat_id: int) -> None:
        super().__init__(callback)
        self._chat_id = chat_id

    def check_update(self, update: object):
        if not isinstance(update, Update) or update.effective_chat is None:
            return False
        if update.effective_chat.id != self._chat_id:
            return False
        return super().check_update(update)
