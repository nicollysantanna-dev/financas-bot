"""Composição: o único lugar que conhece todos os adaptadores."""

from __future__ import annotations

import logging
import os
import sys

import anthropic
from telegram.ext import Application

from financas.adaptadores.claude.interpretador import InterpretadorClaude
from financas.adaptadores.relogio import RelogioSistema
from financas.adaptadores.sqlite.unidade_de_trabalho import FabricaSQLite
from financas.adaptadores.telegram.bot import construir_aplicacao
from financas.aplicacao.compromissos import ServicoCompromissos
from financas.aplicacao.consultas import ServicoConsultas
from financas.aplicacao.historico import ServicoHistorico
from financas.aplicacao.lembretes import ServicoLembretes
from financas.config import Config, ConfigInvalida
from financas.interface.controlador import ControladorBot


def montar(config: Config) -> Application:
    fabrica = FabricaSQLite(config.caminho_banco)
    relogio = RelogioSistema()
    compromissos = ServicoCompromissos(fabrica, relogio)
    interpretador = InterpretadorClaude(
        anthropic.Anthropic(api_key=config.anthropic_api_key), config.modelo_ia
    )
    controlador = ControladorBot(
        compromissos=compromissos,
        consultas=ServicoConsultas(fabrica, relogio),
        historico=ServicoHistorico(fabrica, relogio),
        interpretador=interpretador,
        relogio=relogio,
    )
    lembretes = ServicoLembretes(fabrica, relogio, config.dias_antecedencia)
    return construir_aplicacao(config, controlador, lembretes, compromissos, ao_backup=lambda: None)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)  # não logar URLs com o token
    try:
        config = Config.de_ambiente(os.environ)
    except ConfigInvalida as erro:
        sys.exit(str(erro))
    montar(config).run_polling()
