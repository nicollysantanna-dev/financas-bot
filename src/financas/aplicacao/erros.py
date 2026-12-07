"""Erros de aplicação. As mensagens são mostradas à usuária."""


class ErroDeAplicacao(Exception):
    pass


class NaoEncontrado(ErroDeAplicacao):
    pass


class CampoInvalido(ErroDeAplicacao, ValueError):
    pass


class InterpretacaoFalhou(ErroDeAplicacao):
    pass


class JaDesfeito(ErroDeAplicacao):
    pass


class ConflitoAoDesfazer(ErroDeAplicacao):
    pass
