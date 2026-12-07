from financas.dominio.auditoria import Origem
from financas.dominio.compromisso import TipoCompromisso
from tests.construtores import uma_proposta
from tests.interface.helpers import acao_com_prefixo, acoes


def _cadastrar(ctrl, **campos):
    return ctrl._compromissos.cadastrar(uma_proposta(**campos), Origem.MANUAL)


def test_panorama_vazio(ctrl):
    assert ctrl.comando("panorama").texto.startswith("Nenhum compromisso cadastrado")


def test_panorama_com_dados(ctrl):
    _cadastrar(ctrl)
    assert "🔁 Custo fixo mensal: R$ 1.500,00" in ctrl.comando("panorama").texto


def test_pagar_pelo_botao_e_de_novo(ctrl):
    _cadastrar(
        ctrl,
        tipo=TipoCompromisso.PARCELAMENTO,
        descricao="Geladeira",
        parcelas_total=10,
        parcelas_restantes=3,
    )
    r = ctrl.comando("pagar")
    acao = acao_com_prefixo(r, "pagar:")
    assert ctrl.acao(acao).texto.startswith("Pago ✅")
    assert ctrl.acao(acao).texto == "Essa conta já estava paga ✅"


def test_pagar_sem_pendencias(ctrl):
    assert "Nada para pagar" in ctrl.comando("pagar").texto


def test_compromissos_detalhe_editar_e_encerrar(ctrl, fabrica):
    c = _cadastrar(ctrl)
    r = ctrl.comando("compromissos")
    assert acoes(r) == [f"comp:{c.id}"]
    r = ctrl.acao(f"comp:{c.id}")
    assert acoes(r) == [f"editar:{c.id}", f"encerrar:{c.id}"]
    r = ctrl.acao(f"editar:{c.id}")
    ctrl.acao(acao_com_prefixo(r, f"campo:{c.id}:dia_vencimento"))
    r = ctrl.texto("20")
    assert "todo dia 20" in r.texto
    r = ctrl.acao(f"encerrar:{c.id}")
    assert acoes(r) == [f"encerrar_ok:{c.id}"]
    assert ctrl.acao(f"encerrar_ok:{c.id}").texto == "Encerrado: Aluguel"
    with fabrica() as uow:
        assert uow.compromissos.listar_ativos() == []


def test_editar_compromisso_com_valor_invalido(ctrl):
    c = _cadastrar(ctrl)
    r = ctrl.acao(f"editar:{c.id}")
    ctrl.acao(acao_com_prefixo(r, f"campo:{c.id}:dia_vencimento"))
    r = ctrl.texto("40")
    assert "1 e 31" in r.texto


def test_compromissos_vazio(ctrl):
    assert "Nenhum compromisso" in ctrl.comando("compromissos").texto


def test_historico_lista_e_desfaz(ctrl, fabrica):
    c = _cadastrar(ctrl)
    r = ctrl.comando("historico")
    assert "Cadastrou: Aluguel (Imobiliária)" in r.texto
    resposta = ctrl.acao(acao_com_prefixo(r, "desfazer:"))
    assert resposta.texto == "Desfeito: Cadastrou: Aluguel (Imobiliária)"
    with fabrica() as uow:
        assert uow.compromissos.obter(c.id).ativo is False


def test_desfazer_com_conflito_explica(ctrl):
    c = _cadastrar(ctrl)
    ctrl._compromissos.editar(c.id, "valor_parcela", "1.600", Origem.MANUAL)
    ctrl._compromissos.editar(c.id, "valor_parcela", "1.700", Origem.MANUAL)
    r = ctrl.comando("historico")
    desfazer_primeira_edicao = [a for a in acoes(r) if a.startswith("desfazer:")][1]
    assert "alterado depois" in ctrl.acao(desfazer_primeira_edicao).texto


def test_acao_desconhecida(ctrl):
    assert ctrl.acao("xyz:1").texto.startswith("Esse botão não vale mais")


def test_todos_os_botoes_cabem_em_64_bytes(ctrl):
    _cadastrar(ctrl, tipo=TipoCompromisso.EMPRESTIMO, parcelas_total=48, parcelas_restantes=30)
    respostas = [ctrl.comando(c) for c in ["compromissos", "pagar", "historico"]]
    assert all(len(a.encode()) <= 64 for r in respostas for a in acoes(r))


def test_botao_de_campo_antigo_edita_o_compromisso_certo(ctrl, fabrica):
    a = _cadastrar(ctrl, descricao="Luz")
    b = _cadastrar(ctrl, descricao="Água")
    botoes_a = ctrl.acao(f"editar:{a.id}")
    ctrl.acao(f"editar:{b.id}")
    r = ctrl.acao(acao_com_prefixo(botoes_a, f"campo:{a.id}:valor_parcela"))
    assert "Luz" in r.texto
    ctrl.texto("500")
    with fabrica() as uow:
        assert uow.compromissos.obter(a.id).valor_parcela.centavos == 50_000
        assert uow.compromissos.obter(b.id).valor_parcela.centavos == 150_000
