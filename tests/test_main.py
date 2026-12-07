from telegram.ext import Application

from financas.config import Config
from financas.main import montar


def test_montar_compoe_a_aplicacao_com_sqlite(tmp_path):
    config = Config(
        telegram_token="123:abc",
        chat_id=42,
        anthropic_api_key="k",
        caminho_banco=tmp_path / "f.db",
        pasta_backup=tmp_path / "bk",
    )
    app = montar(config)
    assert isinstance(app, Application)
    assert (tmp_path / "f.db").exists()
    assert app.handlers[0]
