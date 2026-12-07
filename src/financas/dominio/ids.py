from uuid import uuid4


def novo_id() -> str:
    """Identificador curto o bastante para caber em callback_data do Telegram (32 chars)."""
    return uuid4().hex
