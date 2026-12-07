"""Exceções de domínio. A mensagem de cada uma já é adequada para mostrar à usuária."""


class ErroDeDominio(Exception):
    """Base de todos os erros de regra de negócio."""


class ValorInvalido(ErroDeDominio, ValueError):
    pass


class CompromissoInvalido(ErroDeDominio, ValueError):
    pass


class OcorrenciaJaPaga(ErroDeDominio):
    pass


class OcorrenciaCancelada(ErroDeDominio):
    pass
