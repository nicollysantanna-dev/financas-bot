import pytest

from financas.dominio.dinheiro import Dinheiro
from financas.dominio.erros import ValorInvalido


@pytest.mark.parametrize(
    "texto,centavos",
    [
        ("1.240,50", 124050),
        ("R$ 40", 4000),
        ("r$40,00", 4000),
        ("40,5", 4050),
        ("23.50", 2350),
        ("1.240", 124000),
        ("1240", 124000),
        (" 7,99 ", 799),
    ],
)
def test_de_texto_aceita_formatos_brasileiros(texto, centavos):
    assert Dinheiro.de_texto(texto) == Dinheiro(centavos)


@pytest.mark.parametrize("texto", ["", "abc", "0", "0,00", "-5", "1,2,3", "12,345"])
def test_de_texto_recusa_invalidos(texto):
    with pytest.raises(ValorInvalido):
        Dinheiro.de_texto(texto)


@pytest.mark.parametrize(
    "centavos,esperado",
    [
        (124050, "R$ 1.240,50"),
        (5, "R$ 0,05"),
        (123456789, "R$ 1.234.567,89"),
        (0, "R$ 0,00"),
        (-1000, "-R$ 10,00"),
    ],
)
def test_formatar(centavos, esperado):
    assert Dinheiro(centavos).formatar() == esperado


def test_aritmetica():
    assert Dinheiro(100) + Dinheiro(50) == Dinheiro(150)
    assert Dinheiro(100) - Dinheiro(150) == Dinheiro(-50)
    assert Dinheiro(890) * 30 == Dinheiro(26700)
    assert sum([Dinheiro(1), Dinheiro(2)], Dinheiro.zero()) == Dinheiro(3)
