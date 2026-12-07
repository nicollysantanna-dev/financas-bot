from datetime import time
from pathlib import Path

import pytest

from financas.config import Config, ConfigInvalida

MINIMO = {"TELEGRAM_TOKEN": "123:abc", "TELEGRAM_CHAT_ID": "42", "ANTHROPIC_API_KEY": "k"}


def test_config_minima_usa_padroes():
    c = Config.de_ambiente(MINIMO)
    assert c.chat_id == 42 and c.hora_lembrete == time(9, 0) and c.dias_antecedencia == 3
    assert c.caminho_banco == Path("data/financas.db") and c.modelo_ia == "claude-haiku-5-5"


def test_config_completa():
    c = Config.de_ambiente(
        {
            **MINIMO,
            "HORA_LEMBRETE": "08:30",
            "DIAS_ANTECEDENCIA": "5",
            "CAMINHO_BANCO": "/x/y.db",
            "MODELO_IA": "m",
        }
    )
    assert c.hora_lembrete == time(8, 30) and c.dias_antecedencia == 5
    assert c.caminho_banco == Path("/x/y.db") and c.modelo_ia == "m"


def test_config_lista_todas_as_faltantes():
    with pytest.raises(ConfigInvalida) as e:
        Config.de_ambiente({"TELEGRAM_TOKEN": "x"})
    assert "TELEGRAM_CHAT_ID" in str(e.value) and "ANTHROPIC_API_KEY" in str(e.value)


@pytest.mark.parametrize(
    "extra",
    [
        {"HORA_LEMBRETE": "25:00"},
        {"HORA_LEMBRETE": "9h"},
        {"TELEGRAM_CHAT_ID": "abc"},
        {"DIAS_ANTECEDENCIA": "-1"},
    ],
)
def test_config_valores_invalidos(extra):
    with pytest.raises(ConfigInvalida) as e:
        Config.de_ambiente({**MINIMO, **extra})
    assert list(extra)[0] in str(e.value)
