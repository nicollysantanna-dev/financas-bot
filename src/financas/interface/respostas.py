"""Resposta independente de canal: o adaptador do Telegram só traduz isto."""

from __future__ import annotations

from dataclasses import dataclass

LIMITE_CALLBACK_BYTES = 64  # limite do Telegram para callback_data


@dataclass(frozen=True)
class Botao:
    texto: str
    acao: str

    def __post_init__(self) -> None:
        if len(self.acao.encode()) > LIMITE_CALLBACK_BYTES:
            raise ValueError(f"ação do botão passa de {LIMITE_CALLBACK_BYTES} bytes: {self.acao}")


@dataclass(frozen=True)
class Resposta:
    texto: str
    botoes: tuple[tuple[Botao, ...], ...] = ()
