from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from financas.aplicacao.historico import ItemHistorico
from financas.dominio.auditoria import Origem
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.panorama import calcular_panorama
from financas.interface.formatacao import (
    formatar_compromisso,
    formatar_data,
    formatar_item_historico,
    formatar_panorama,
    formatar_proposta,
)
from financas.interface.respostas import Botao
from tests.construtores import um_compromisso, uma_proposta
from tests.dominio.test_panorama import HOJE, cenario  # noqa: F401 - fixture


def test_formatar_data():
    assert formatar_data(date(2026, 12, 10)) == "10/12/2026"


def test_panorama_completo(cenario):  # noqa: F811
    p = calcular_panorama(cenario.compromissos, cenario.ocorrencias, HOJE)
    por_id = {c.id: c for c in cenario.compromissos}
    texto = formatar_panorama(p, por_id, HOJE)
    linhas = texto.splitlines()
    assert linhas[0] == "💸 Você deve: R$ 29.440,00 (inclui valores estimados)"
    assert "🔁 Custo fixo mensal: R$ 1.555,90" in linhas
    assert "• Caixa: R$ 26.700,00" in linhas
    assert "💡 Quitando hoje você economizaria R$ 5.700,00" in linhas
    assert "⚠️ Atrasadas" in linhas
    assert "• 05/12 Aluguel (Imobiliária) — R$ 1.500,00" in linhas
    assert "📅 Próximos 30 dias" in linhas
    assert "• 15/12 Cartão Nubank (Nubank) — R$ 1.240,00 (estimado)" in linhas
    assert "🔄 Atualize o saldo de quitação de: Caixa" in linhas
    assert linhas.index("⚠️ Atrasadas") < linhas.index("📅 Próximos 30 dias")


def test_panorama_sem_atrasadas_nao_mostra_secao():
    c = um_compromisso()
    p = calcular_panorama([c], [], HOJE)
    texto = formatar_panorama(p, {c.id: c}, HOJE)
    assert "⚠️ Atrasadas" not in texto and "💡" not in texto
    assert texto.startswith("💸 Você deve: R$ 0,00\n")


def test_panorama_vazio():
    p = calcular_panorama([], [], HOJE)
    assert formatar_panorama(p, {}, HOJE) == (
        "Nenhum compromisso cadastrado ainda. Use /novo ou me conte em uma frase."
    )


def test_formatar_compromisso_emprestimo():
    c = um_compromisso(
        descricao="Carro",
        credor="Caixa",
        tipo=TipoCompromisso.EMPRESTIMO,
        valor_parcela=Dinheiro(89_000),
        parcelas_total=48,
        parcelas_restantes=30,
        saldo_quitacao=Dinheiro(2_100_000),
        saldo_quitacao_em=date(2026, 12, 1),
    )
    texto = formatar_compromisso(c)
    assert "Carro (Caixa)" in texto and "Empréstimo/financiamento" in texto
    assert "R$ 890,00 todo dia 10" in texto and "30 de 48 parcelas restantes" in texto
    assert "Saldo para quitar: R$ 21.000,00 (em 01/12/2026)" in texto


def test_formatar_proposta():
    texto = formatar_proposta(uma_proposta())
    assert "Aluguel (Imobiliária)" in texto and "Conta fixa" in texto and "R$ 1.500,00" in texto


def test_formatar_item_historico():
    item = ItemHistorico(
        "x",
        datetime(2026, 12, 7, 9, 5, tzinfo=ZoneInfo("America/Sao_Paulo")),
        Origem.IA,
        "Cadastrou: Aluguel (Imobiliária)",
        True,
    )
    assert formatar_item_historico(item) == (
        "07/12 09:05 · Cadastrou: Aluguel (Imobiliária) (desfeito)"
    )


def test_botao_limita_callback_a_64_bytes():
    Botao("ok", "x" * 64)
    with pytest.raises(ValueError):
        Botao("ok", "x" * 65)


def test_formatar_lembrete():
    from financas.aplicacao.lembretes import Lembrete
    from financas.interface.formatacao import formatar_lembrete
    from tests.construtores import uma_ocorrencia

    c = um_compromisso(tipo=TipoCompromisso.CARTAO, descricao="Cartão", credor="Nubank")
    hoje = formatar_lembrete(Lembrete(uma_ocorrencia(estimado=True), c, 0))
    assert hoje == "⏰ Vence HOJE: Cartão (Nubank) — R$ 1.500,00 (estimado)"
    antes = formatar_lembrete(Lembrete(uma_ocorrencia(), c, 3))
    assert antes == "🔔 Em 3 dias (10/12): Cartão (Nubank) — R$ 1.500,00"
