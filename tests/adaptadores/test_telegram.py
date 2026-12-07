from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest
from telegram import Update, User

from financas.adaptadores.telegram.bot import construir_aplicacao, para_teclado
from financas.aplicacao.compromissos import ServicoCompromissos
from financas.aplicacao.consultas import ServicoConsultas
from financas.aplicacao.historico import ServicoHistorico
from financas.aplicacao.lembretes import ServicoLembretes
from financas.config import Config
from financas.interface.controlador import ControladorBot
from financas.interface.respostas import Botao, Resposta
from tests.construtores import uma_proposta
from tests.fakes import FabricaMemoria, InterpretadorFake, RelogioFixo

AUTORIZADO = 42


def test_para_teclado_sem_botoes():
    assert para_teclado(Resposta("oi")) is None


def test_para_teclado_preserva_linhas_e_acoes():
    teclado = para_teclado(
        Resposta("oi", ((Botao("a", "x:1"), Botao("b", "x:2")), (Botao("c", "y"),)))
    )
    linhas = teclado.inline_keyboard
    assert [[b.callback_data for b in linha] for linha in linhas] == [["x:1", "x:2"], ["y"]]
    assert linhas[0][1].text == "b"


@pytest.fixture
def app():
    fabrica, relogio = FabricaMemoria(), RelogioFixo(date(2026, 12, 7))
    compromissos = ServicoCompromissos(fabrica, relogio)
    controlador = ControladorBot(
        compromissos,
        ServicoConsultas(fabrica, relogio),
        ServicoHistorico(fabrica, relogio),
        InterpretadorFake(uma_proposta()),
        relogio,
    )
    config = Config(
        telegram_token="123:abc",
        chat_id=AUTORIZADO,
        anthropic_api_key="k",
        hora_lembrete=time(8, 30),
    )
    app = construir_aplicacao(
        config,
        controlador,
        ServicoLembretes(fabrica, relogio),
        compromissos,
        ao_backup=lambda: None,
    )
    # simula bot já inicializado (CommandHandler consulta o username do bot)
    app.bot._bot_user = User(id=1, first_name="bot", is_bot=True, username="meubot")
    return app


def _update(bot, chat_id, texto="/panorama", callback=False):
    mensagem = {
        "message_id": 1,
        "date": 0,
        "text": texto,
        "chat": {"id": chat_id, "type": "private"},
        "from": {"id": chat_id, "is_bot": False, "first_name": "x"},
    }
    if texto.startswith("/"):
        mensagem["entities"] = [{"type": "bot_command", "offset": 0, "length": len(texto)}]
    if callback:
        dados = {
            "update_id": 1,
            "callback_query": {
                "id": "1",
                "chat_instance": "1",
                "data": "pagar:x",
                "message": mensagem,
                "from": mensagem["from"],
            },
        }
    else:
        dados = {"update_id": 1, "message": mensagem}
    return Update.de_json(dados, bot)


def _aceitos(app, update):
    return [h for h in app.handlers[0] if h.check_update(update)]


@pytest.mark.parametrize(
    "texto,callback", [("/panorama", False), ("/novo", False), ("aluguel 1500", False), ("x", True)]
)
def test_handlers_aceitam_so_o_chat_autorizado(app, texto, callback):
    assert _aceitos(app, _update(app.bot, AUTORIZADO, texto, callback))
    assert not _aceitos(app, _update(app.bot, 999, texto, callback))


def test_job_diario_no_horario_e_fuso_certos(app):
    [diario] = [j for j in app.job_queue.jobs() if j.name == "rotina_diaria"]
    gatilho = diario.job.trigger
    assert str(gatilho.timezone) == "America/Sao_Paulo"
    proxima = gatilho.get_next_fire_time(None, datetime.now(ZoneInfo("America/Sao_Paulo")))
    assert (proxima.hour, proxima.minute) == (8, 30)
    assert proxima.tzinfo.utcoffset(proxima) == ZoneInfo("America/Sao_Paulo").utcoffset(proxima)
    assert any(j.name == "rotina_ao_iniciar" for j in app.job_queue.jobs())
